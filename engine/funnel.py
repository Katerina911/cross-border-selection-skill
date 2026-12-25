#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
funnel.py —— 标准化选品流水线（参数化引擎）

流程（与项目实战完全同口径, 全部阈值来自 SelectionConfig）:
    ① 数据导入   通用模板 CSV（category / price_usd / month_sold_est / review_num / month_sales_est_usd）
    ② 数据清洗   R1 剔带电电子 / R2 剔高物流大件 / R3 变体去重 —— 关键词与开关均可配置
    ③ 类目汇总   按类目统计 n / 中位价 / 切入价(分位可配) / 月销 / 集中度 / 评论中位 / 价格CV
    ④ 三项硬算   市场容量(份额三档) / 净毛利(费率可配+FBA档费) / 评论门槛(并入竞争)
    ⑤ 六维评分   分档锚点可配 + 短板否决 + 加权/TOPSIS 双排序(调用课程程序, 本体未改)
    ⑥ 稳定性验证 bootstrap 有放回重抽 + 权重扰动敏感性
"""
import os, sys
import numpy as np
import pandas as pd

_VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")
if _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)
import sel_scorecard as ss  # 课程程序（vendor 原样副本, 本体未改）

REQUIRED_COLS = ["category", "price_usd", "month_sold_est", "review_num", "month_sales_est_usd"]


# ---------------------------------------------------------------- ① 数据导入
def load_pool(path, category_col="category"):
    """读取通用模板 CSV; 兼容项目原始数据(species+subcat 两列)自动合并为 category"""
    df = pd.read_csv(path, encoding="utf-8-sig")
    if "species" in df.columns and "subcat" in df.columns and category_col not in df.columns:
        df["category"] = df["species"].astype(str) + " " + df["subcat"].astype(str)
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"数据缺少必填列: {missing}；请按 data/data_template.csv 模板整理")
    for c in REQUIRED_COLS[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["price_usd", "month_sold_est", "review_num", "month_sales_est_usd"])
    return df.reset_index(drop=True)


# ---------------------------------------------------------------- ② 数据清洗
def clean(df, cfg):
    """返回 (保留df, 剔除df[含原因])。clean_mode=reuse 时沿用数据中的 final_keep 标记"""
    if cfg.clean_mode == "reuse" and "final_keep" in df.columns:
        keep = df["final_keep"].astype(str) == "True"
        kept, dropped = df[keep].copy(), df[~keep].copy()
        dropped["剔除原因"] = "沿用已验证清洗标记(与项目留痕同血统)"
        return kept.reset_index(drop=True), dropped.reset_index(drop=True)

    text_cols = [c for c in ("category", "leaf_name", "keywords", "title") if c in df.columns]
    reasons = []
    keep_mask = []
    for _, r in df.iterrows():
        text = " ".join(str(r[c]) for c in text_cols).lower()
        if any(k.lower() in text for k in cfg.electronic_keywords):
            keep_mask.append(False); reasons.append("R1 剔带电电子(认证/电池运输受限)")
        elif any(k.lower() in text for k in cfg.bulky_keywords):
            keep_mask.append(False); reasons.append("R2 剔高物流大件(头程/仓储成本过高)")
        else:
            keep_mask.append(True); reasons.append("")
    df = df.copy(); df["_keep"] = keep_mask; df["_reason"] = reasons

    # R3 变体去重: 同类目下 评论数+评分+上架时间 全同 → 视为同一父 listing 的变体, 保月销最高
    if cfg.variant_dedupe and all(c in df.columns for c in ("rating", "listed_date")):
        grp = ["category", "review_num", "rating", "listed_date"]
        for _, gidx in df[df["_keep"]].groupby(grp).groups.items():
            if len(gidx) > 1:
                best = df.loc[list(gidx), "month_sold_est"].idxmax()
                for i in gidx:
                    if i != best:
                        df.at[i, "_keep"] = False
                        if not df.at[i, "_reason"]:
                            df.at[i, "_reason"] = "R3 变体去重(同款保留月销最高一条)"
    kept = df[df["_keep"]].drop(columns=["_keep", "_reason"]).reset_index(drop=True)
    dropped = df[~df["_keep"]].copy()
    dropped["剔除原因"] = dropped["_reason"].replace("", "其他")
    dropped = dropped.drop(columns=["_keep", "_reason"]).reset_index(drop=True)
    return kept, dropped


# ---------------------------------------------------------------- ③ 类目汇总
def summarize(kept, cfg):
    out = []
    for cat, g in kept.groupby("category"):
        prices = g["price_usd"].to_numpy()
        solds = g["month_sold_est"].to_numpy()
        revs = g["review_num"].to_numpy()
        sales = g["month_sales_est_usd"].to_numpy()
        n = len(g)
        med_price = float(np.median(prices))
        entry_price = float(np.percentile(prices, cfg.entry_percentile * 100))
        med_sold = float(np.median(solds))
        sum_sold = float(solds.sum())
        head_share = float(sales.max() / sales.sum()) if sales.sum() > 0 else 1.0
        med_rev = float(np.median(revs))
        cv = float(np.std(prices, ddof=0) / np.mean(prices)) if np.mean(prices) > 0 else 0.0
        out.append({"category": cat, "n": n, "med_price": med_price,
                    "entry_price": entry_price, "med_sold": med_sold,
                    "sum_sold": sum_sold, "head_share": head_share,
                    "med_rev": med_rev, "cv": cv})
    return pd.DataFrame(out).sort_values("category").reset_index(drop=True)


# ---------------------------------------------------------------- ④ 三项硬算
def _fba_fee(p, cfg):
    for upper, fee in cfg.fba_tiers:
        if p <= upper:
            return float(fee)
    return float(cfg.fba_tiers[-1][1])


def net_margin(p, purchase_usd, cfg):
    pc = p * cfg.purchase_ratio if purchase_usd is None else purchase_usd
    nm = p - pc - p * cfg.fee_rate_sum() - _fba_fee(p, cfg)
    return nm / p


def hard_calc(summary, cfg):
    rows = []
    for _, r in summary.iterrows():
        cat = r["category"]
        lo_u, hi_u = r["sum_sold"], r["sum_sold"] / cfg.top_share_assumption
        cap = {}
        for sh in cfg.share_tiers:
            need = cfg.target_units / sh
            cap[f"{sh:.0%}"] = ("达标" if lo_u >= need else "边缘" if hi_u >= need else "不达标",
                                round(need))
        purchase = cfg.real_cost.get(cat)
        nm = net_margin(r["entry_price"], purchase, cfg)
        nm_med = net_margin(r["med_price"], purchase, cfg)
        rows.append({
            "类目": cat, "样本n": int(r["n"]),
            "月销估区间(件)": f"[{lo_u:.0f}, {hi_u:.0f}]",
            **{f"容量@{k}": f"{v[0]}(需≥{v[1]})" for k, v in cap.items()},
            "切入价$(75分位)": round(r["entry_price"], 2),
            "净毛利率@切入价%": round(nm * 100, 1),
            "净毛利率@中位价%(对照)": round(nm_med * 100, 1),
            "采购口径": "实价" if purchase is not None else f"假设{cfg.purchase_ratio:.0%}",
            "毛利判定": "低于警戒线" if nm < cfg.margin_warning else "过线",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 分档工具
def _score_from_bins(value, bins, default=1):
    """升序口径: bins 为 [阈值, 得分] 对, 命中首个 value>=阈值 的档取其得分, 否则取 default"""
    for threshold, score in bins:
        if value >= threshold:
            return score
    return default


def _score_from_bins_desc(value, bins, default=1):
    """降序口径(值越小越好): bins 为 [上限阈值, 得分] 对, 命中首个 value<=阈值 的档取其得分"""
    for threshold, score in bins:
        if value <= threshold:
            return score
    return default


def _manual_score_for(category, values, mapping, default):
    """优先使用 CSV 中逐商品提供的人工分；没有时再查配置映射和默认分。"""
    if values is not None:
        s = pd.to_numeric(pd.Series(values), errors="coerce").dropna()
        if len(s):
            return int(round(float(s.median())))
    if category in mapping:
        return int(mapping[category])
    return int(default)


def dims_from(row_prices, row_solds, row_revs, row_sales, purchase_usd, cfg,
              category=None, logistics_values=None, supply_values=None):
    """单类目(或一次重抽样本)的六维打分, 与项目实战同口径"""
    med = float(np.median(row_solds))
    h = float(row_sales.max() / row_sales.sum()) if row_sales.sum() > 0 else 1.0
    med_rev = float(np.median(row_revs))
    cv = float(np.std(row_prices, ddof=0) / np.mean(row_prices)) if np.mean(row_prices) > 0 else 0.0
    entry = float(np.percentile(row_prices, cfg.entry_percentile * 100))
    nm = net_margin(entry, purchase_usd, cfg)
    logistics = _manual_score_for(
        category, logistics_values, cfg.category_logistics, cfg.logistics_score)
    supply = _manual_score_for(
        category, supply_values, cfg.category_supply, cfg.supply_score)
    return [
        _score_from_bins(med, cfg.demand_bins),
        min(_score_from_bins_desc(h, cfg.conc_bins),
            _score_from_bins_desc(med_rev, cfg.rev_bins)),
        _score_from_bins(nm, cfg.margin_bins),
        _score_from_bins(cv, cfg.diff_bins, default=2),
        logistics, supply,
    ]


# ---------------------------------------------------------------- ⑤ 六维评分与排名
def score_rank(summary, kept, cfg):
    # 课程程序本体不改, 仅在入口替换权重（与项目实战同口径, 留痕声明一致）
    for c in ss.CRITERIA:
        c["weight"] = cfg.weights[c["key"]]
    crit_keys = list(cfg.weights.keys())
    pools, mat, veto = {}, [], []
    for _, r in summary.iterrows():
        cat = r["category"]
        g = kept[kept["category"] == cat]
        pools[cat] = (g["price_usd"].to_numpy(), g["month_sold_est"].to_numpy(),
                      g["review_num"].to_numpy(), g["month_sales_est_usd"].to_numpy(),
                      cfg.real_cost.get(cat))
        d = dims_from(
            *pools[cat], cfg, category=cat,
            logistics_values=g["logistics_score"].to_numpy() if "logistics_score" in g else None,
            supply_values=g["supply_score"].to_numpy() if "supply_score" in g else None,
        )
        mat.append({"类目": cat, **dict(zip(crit_keys, d))})
        lows = [(k, v) for k, v in zip(crit_keys, d) if v < cfg.veto_threshold]
        if lows:
            veto.append({"类目": cat, "否决维度": ";".join(f"{k}={v}" for k, v in lows),
                         "样本n": int(r["n"])})

    df = pd.DataFrame(mat).set_index("类目")
    df_all = df.copy()
    ws = ss.weighted_score(df, crit_keys)
    ts = ss.topsis(df, crit_keys)
    df_all["加权得分"] = ws.round(3); df_all["TOPSIS接近度"] = ts.round(3)
    df_all["加权排名"] = ws.rank(ascending=False, method="min").astype(int)
    df_all["TOPSIS排名"] = ts.rank(ascending=False, method="min").astype(int)

    if veto:
        alive_idx = [v["类目"] for v in veto]
        df_out = df_all.drop(index=alive_idx)
    else:
        df_out = df_all.copy()
    crit_alive = [c for c in crit_keys]
    ws2 = ss.weighted_score(df_out[crit_alive], crit_alive)
    ts2 = ss.topsis(df_out[crit_alive], crit_alive)
    df_out["加权得分"] = ws2.round(3); df_out["TOPSIS接近度"] = ts2.round(3)
    df_out["加权排名"] = ws2.rank(ascending=False, method="min").astype(int)
    df_out["TOPSIS排名"] = ts2.rank(ascending=False, method="min").astype(int)
    df_out = df_out.sort_values("加权排名")

    flip = None
    if len(df_out) >= 2:
        flip = float(ss.sensitivity(df_out[crit_alive], crit_alive,
                                    base_rank=0, jitter=cfg.sensitivity_jitter))
    return df_all, df_out, veto, flip


# ---------------------------------------------------------------- ⑥ 稳定性验证(bootstrap)
def bootstrap(summary, kept, cfg):
    """与项目 s1_bootstrap.py 完全同口径: 有放回重抽 → 重打分 → 否决 → 排名"""
    crit_keys = list(cfg.weights.keys())
    rng = np.random.default_rng(cfg.boot_seed)
    # pools 按数据中类目首次出现的顺序建立（决定 rng 消耗序列, 与项目实战同构）
    pools = {}
    for cat in kept["category"].drop_duplicates():
        g = kept[kept["category"] == cat]
        pools[cat] = (
            g["price_usd"].to_numpy(),
            g["month_sold_est"].to_numpy(),
            g["review_num"].to_numpy(),
            g["month_sales_est_usd"].to_numpy(),
            cfg.real_cost.get(cat),
            len(g),
            g["logistics_score"].to_numpy() if "logistics_score" in g else None,
            g["supply_score"].to_numpy() if "supply_score" in g else None,
        )
    cands = list(pools)
    rank_cnt = {c: {1: 0, 2: 0, 3: 0} for c in cands}
    veto_cnt = {c: 0 for c in cands}
    score_samples = {c: [] for c in cands}
    for _ in range(cfg.n_boot):
        alive, wscore = [], {}
        for c in cands:
            pr, so, re_, sa, cost, n, logistics_values, supply_values = pools[c]
            idx = rng.integers(0, n, size=n)
            d = dims_from(
                pr[idx], so[idx], re_[idx], sa[idx], cost, cfg,
                category=c,
                logistics_values=(logistics_values[idx] if logistics_values is not None else None),
                supply_values=(supply_values[idx] if supply_values is not None else None),
            )
            if min(d) < cfg.veto_threshold:
                veto_cnt[c] += 1
                continue
            w = sum(cfg.weights[k] * v for k, v in zip(crit_keys, d))
            alive.append(c); wscore[c] = w; score_samples[c].append(w)
        if len(alive) >= 2:
            order = sorted(alive, key=lambda c: -wscore[c])
            ranks, prev, r_ = {}, None, 0
            for i, c in enumerate(order, 1):
                if wscore[c] != prev:
                    r_ = i; prev = wscore[c]
                ranks[c] = r_
            for c in alive:
                if ranks[c] in rank_cnt[c]:
                    rank_cnt[c][ranks[c]] += 1
    rows = []
    for c in cands:
        has_scores = bool(score_samples[c])
        s = np.array(score_samples[c]) if has_scores else np.array([])
        rows.append({"类目": c, "样本n": pools[c][5],
                     "抽样中位得分": round(float(np.median(s)), 3) if has_scores else "—",
                     "得分5%-95%区间": (f"[{np.percentile(s,5):.2f}, {np.percentile(s,95):.2f}]"
                                        if has_scores else "—"),
                     "P(第1名)": f"{rank_cnt[c][1]/cfg.n_boot:.1%}",
                     "P(第2名)": f"{rank_cnt[c][2]/cfg.n_boot:.1%}",
                     "P(第3名)": f"{rank_cnt[c][3]/cfg.n_boot:.1%}",
                     "P(被否决)": f"{veto_cnt[c]/cfg.n_boot:.1%}"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 全流程
def run_all(csv_path, cfg):
    df = load_pool(csv_path)
    kept, dropped = clean(df, cfg)
    summary = summarize(kept, cfg)
    hard = hard_calc(summary, cfg)
    df_all, df_out, veto, flip = score_rank(summary, kept, cfg)
    boot = bootstrap(summary, kept, cfg)
    return {"raw": df, "kept": kept, "dropped": dropped, "summary": summary,
            "hard": hard, "score_all": df_all, "score_final": df_out,
            "veto": veto, "sensitivity_flip": flip, "bootstrap": boot, "cfg": cfg}
