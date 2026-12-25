#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stages.py —— 跨境选品七层漏斗 · 各阶段实现（仅 Python 标准库，零第三方依赖）

与课程程序库的关系：
    加权评分卡 / TOPSIS / 权重敏感性的算法与本目录 lib/sel_scorecard.py
    （课程原版，原样保留、不改逻辑）完全一致：TOPSIS 同为
    "向量归一化 → 加权 → 理想解/负理想解 → 相对接近度" 四步法。
    本文件用标准库重写同一算法以便零依赖运行；lib/ 下课程原版可用于溯源与教学对照。

三条铁律（与项目答辩口径一致）：
    1. 数据只允许两种来源：授权数据服务商导出 + 平台官网人工逐条核对；
       本工具不做任何网页抓取。
    2. 未人工核对的数据一律不入池（防污染）。
    3. 所有阈值、权重、排除标准、人工打分全部写在 config.toml 里，
       代码里不藏数——"换一个大类"只需要换参数和数据，不需要改代码。
"""

from __future__ import annotations

import csv
import math
import random
import re
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path

# 输入数据池的必需字段（规范见 README「输入数据规范」一节）
REQUIRED_COLUMNS = [
    "species", "subcat", "sku", "title", "price", "rating", "reviews",
    "month_sold_est", "month_sales_est_usd", "on_sale_time", "rank",
]
GENERIC_COLUMNS = [
    "category", "price_usd", "month_sold_est", "review_num",
    "month_sales_est_usd",
]

RULE_R1 = "R1 电子款"
RULE_R2 = "R2 大件"
RULE_R3 = "R3 变体去重"


# =============================================================== 基础工具
def _f(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _i(v, default=0):
    return int(_f(v, default))


def quantile(sorted_vals, q):
    """线性插值分位数（与 numpy 默认口径一致）。输入必须已升序排序。"""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def band_score(value, bands, default=1):
    """按 config 分档表打分：自上而下第一个命中的档位生效。"""
    for b in bands:
        if "min" in b and value >= b["min"]:
            return b["score"]
        if "max" in b and value <= b["max"]:
            return b["score"]
    return default


def cat_key(row):
    """类目主键：species_subcat（如 cat_collars），与 config 中的键对应。"""
    if row.get("category"):
        return row["category"]
    return f'{row["species"]}_{row["subcat"]}'


def read_pool(path):
    """读取核对后的数据池 CSV（utf-8-sig），并做类型规整。"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        generic = all(c in fields for c in GENERIC_COLUMNS)
        legacy = all(c in fields for c in REQUIRED_COLUMNS)
        if not generic and not legacy:
            missing_generic = [c for c in GENERIC_COLUMNS if c not in fields]
            missing_legacy = [c for c in REQUIRED_COLUMNS if c not in fields]
            raise SystemExit(
                f"[输入] 字段不完整。通用模板缺少：{missing_generic}；"
                f"旧模板缺少：{missing_legacy}（字段规范见 README）")
        rows = []
        for r in reader:
            if generic:
                category = (r.get("category") or "").strip()
                rows.append({
                    "category": category,
                    "species": (r.get("species") or "").strip(),
                    "subcat": (r.get("subcat") or category).strip(),
                    "sku": (r.get("asin") or r.get("sku") or "").strip(),
                    "title": (r.get("title") or r.get("leaf_name") or category).strip(),
                    "price": _f(r.get("price_usd")),
                    "rating": _f(r.get("rating")),
                    "reviews": _i(r.get("review_num")),
                    "month_sold_est": _i(r.get("month_sold_est")),
                    "month_sales_est_usd": _f(r.get("month_sales_est_usd")),
                    "on_sale_time": (r.get("listed_date") or "").strip(),
                    "rank": _i(r.get("rank")),
                })
            else:
                rows.append({
                    "species": (r.get("species") or "").strip(),
                    "subcat": (r.get("subcat") or "").strip(),
                    "sku": (r.get("sku") or "").strip(),
                    "title": (r.get("title") or "").strip(),
                    "price": _f(r.get("price")),
                    "rating": _f(r.get("rating")),
                    "reviews": _i(r.get("reviews")),
                    "month_sold_est": _i(r.get("month_sold_est")),
                    "month_sales_est_usd": _f(r.get("month_sales_est_usd")),
                    "on_sale_time": (r.get("on_sale_time") or "").strip(),
                    "rank": _i(r.get("rank")),
                })
    if not rows:
        raise SystemExit("[输入] 数据池为空")
    return rows


def write_csv(path, rows, fieldnames):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


# ============================================== 第 1 层 类目判定（人工，落地执行）
def stage1_apply(cfg, rows):
    """类目级判定结果在 config[filter.verdicts] 逐条留痕；本函数只负责执行与出表。
    （35→8 那种"人拍板"发生在上游，判过的每一条理由都应写进 config。）"""
    v = cfg["filter"]["verdicts"]
    kept_names = list(v.get("kept", []))
    excluded = list(v.get("excluded", []))  # [{name, rules, reason}]
    kept_set = set(kept_names)
    in_pool, dropped = [], []
    for r in rows:
        (in_pool if cat_key(r) in kept_set else dropped).append(r)
    outside = sorted({cat_key(r) for r in dropped})
    if outside:
        print(f"[层1] 警告：输入池含 {len(outside)} 个未通过类目判定的类目，已按配置剔除：{outside}")
    return in_pool, dropped, kept_names, excluded


# ============================================== 第 4 层 清洗（R1 / R2 / R3）
def _norm_title(t):
    """标题归一化：去括号内容（颜色/尺寸等变体词）、压标点、压空格。"""
    t = re.sub(r"\([^)]*\)", " ", t.lower())
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def stage2_clean(cfg, rows):
    """R1 电子款 / R2 大件：标题命中关键词即剔（关键词表在 config，可换大类重配）；
    R3 变体去重：同款多规格只保留代表款（保留口径可配 highest_sales / median_price）。"""
    cl = cfg["cleaning"]
    elec = [w.lower() for w in cl.get("electronic_keywords", [])]
    over = [w.lower() for w in cl.get("oversize_keywords", [])]
    kept, log = [], []
    for r in rows:
        t = r["title"].lower()
        hit = next((w for w in elec if w in t), None)
        if hit:
            log.append({**r, "rule": RULE_R1, "detail": f"标题命中关键词“{hit}”（对应 S2 带电/电子件）"})
            continue
        hit = next((w for w in over if w in t), None)
        if hit:
            log.append({**r, "rule": RULE_R2, "detail": f"标题命中关键词“{hit}”（对应 S3 物流成本过高）"})
            continue
        kept.append(r)
    mode = cl.get("dedup", "highest_sales")
    if mode and mode != "off":
        groups = {}
        for r in kept:
            key = (cat_key(r),
                   _norm_title(r["title"]) if cl.get("dedup_title_normalize", True) else r["title"].lower())
            groups.setdefault(key, []).append(r)
        survivors = []
        for g in groups.values():
            if len(g) == 1:
                survivors.append(g[0])
                continue
            if mode == "median_price":
                med = statistics.median(sorted(x["price"] for x in g))
                rep = min(g, key=lambda x: (abs(x["price"] - med), -x["reviews"], x["sku"]))
            else:  # highest_sales（答辩口径：同款只保留销量最高的款）
                rep = max(g, key=lambda x: (x["month_sales_est_usd"], x["reviews"]))
            survivors.append(rep)
            for x in g:
                if x["sku"] != rep["sku"]:
                    log.append({**x, "rule": RULE_R3,
                                "detail": f"与代表款 {rep['sku']} 同款（保留口径：{mode}）"})
        kept = survivors
    return kept, log


# ============================================== 第 5 层 三项硬算（生死线）
def stage3_hardcalc(cfg, raw_by_cat, clean_by_cat):
    """容量 / 净毛利两项生死线（评论门槛并入第 6 层竞争维度，按最坏情况算）。
    任一不过线，整个类目出局（不做平均分美化）。

    口径与答辩终评一致：
      净毛利 = (切入价 − 采购 − 切入价×(头程+佣金+广告+退货) − FBA档费) ÷ 切入价
               切入价 = 类目代表池价格 75 分位（小卖家不做低价战，取中高位切入）
               两条线：毛利 < 硬底线(10%) 直接出局；10%~15% 为“踩线存活”
               （毛利分只有 2 分，靠其他维拉不动就自然沉底——答辩口径中
                 狗喂食 12.0% 即属此档）。
      容量   = 核对全池月销总量 × 可得份额 ≥ 目标月销
               容量看“核对全池”而非清洗池：清洗剔的是重复代表款与违禁款，
               不改变市场总量（与第 6 层“市场结构看全池”同一口径）。
    """
    hc = cfg["hardcalc"]
    overhead = sum(hc["overhead"].values())
    tiers = hc["fba_tiers"]
    share = hc.get("capacity_share", 0.20)
    target = hc["target_month_sales"]
    floor = hc.get("margin_hard_floor", 0.10)
    warn = hc["margin_warning_line"]
    results = []
    for cat in sorted(set(raw_by_cat) | set(clean_by_cat)):
        g_raw = raw_by_cat.get(cat, [])
        g_clean = clean_by_cat.get(cat, [])
        prices = sorted(x["price"] for x in g_clean)
        entry = quantile(prices, hc["entry_price_quantile"]) if prices else 0.0
        cost = hc["procurement_cost"].get(cat, entry * hc["default_cost_ratio"]) if prices else 0.0
        fba = next((t["fee"] for t in tiers if entry <= t["max_price"]), tiers[-1]["fee"]) if prices else 0.0
        margin = (entry - cost - entry * overhead - fba) / entry if entry > 0 else -9.99
        total_units = sum(x["month_sold_est"] for x in g_raw)
        sales = sorted(x["month_sales_est_usd"] for x in g_clean or g_raw)
        cap_ok = total_units * share >= target
        if margin < floor:
            margin_ok, gray = False, False
        elif margin < warn:
            margin_ok, gray = True, True
        else:
            margin_ok, gray = True, False
        verdict = "PASS" if (cap_ok and margin_ok) else "FAIL"
        results.append({
            "subcat": cat, "n_raw": len(g_raw), "n": len(g_clean),
            "median_price": round(quantile(prices, 0.5), 2),
            "entry_price": round(entry, 2),
            "procurement_cost": round(cost, 2),
            "fba_fee": fba,
            "overhead_pct": round(overhead, 3),
            "net_margin": round(margin, 4),
            "capacity_total_units": total_units,
            "capacity_at_share": round(total_units * share),
            "capacity_ok": cap_ok,
            "margin_ok": margin_ok,
            "gray_zone": gray,
            "rev_p25": round(quantile(sales, 0.25), 1),
            "rev_p75": round(quantile(sales, 0.75), 1),
            "verdict": verdict,
        })
    return results


# ============================================== 第 6 层 六维评分 + 短板否决
def brand_share(rows, stopwords):
    """头部品牌份额：取标题首词（仅纯字母词、且不在通用词表里）出现最多的占比。
    这是启发式识别，结果写入打分依据表供人工复核。"""
    c = Counter()
    for r in rows:
        parts = r["title"].split()
        if not parts:
            continue
        tok = parts[0].strip(",.!?").lower()
        if tok.isalpha() and tok not in stopwords:
            c[tok] += 1
    if not c:
        return 0.0, "-"
    name, n = c.most_common(1)[0]
    return n / len(rows), name


def stage4_score(cfg, hardcalc_results, pool_clean_by_cat, pool_raw_by_cat):
    """六维：需求/竞争/毛利/差异化 由数据自动计算；物流/供应链 为人工输入
    （打分与依据写在 config[scorecard.manual_scores / manual_basis]）。
    市场结构指标（月销中位、评论中位、品牌份额）看核对全池；
    价格指标（切入价、毛利、CV）看清洗代表池——去重不改市场结构，只改产品口径。"""
    scfg = cfg["scorecard"]
    weights = scfg["weights"]
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise SystemExit("[配置] 六维权重之和必须为 1")
    manual = scfg.get("manual_scores", {})
    stopwords = set(cfg["filter"].get("brand_stopwords", []))
    agg = scfg.get("competition_aggregation", "min")
    matrix, basis, vetoed = {}, {}, {}
    veto_floor = scfg.get("veto_floor", 2)
    for res in hardcalc_results:
        cat = res["subcat"]
        if res["verdict"] != "PASS":
            continue
        g_clean = pool_clean_by_cat.get(cat, [])
        g_raw = pool_raw_by_cat.get(cat, g_clean)
        sold = sorted(x["month_sold_est"] for x in g_raw)
        revs = sorted(x["reviews"] for x in g_raw)
        med_sold = quantile(sold, 0.5)
        med_rev = quantile(revs, 0.5)
        demand = band_score(med_sold, scfg["demand_bands"])
        rev_score = band_score(med_rev, scfg["competition_review_bands"])
        share, top_brand = brand_share(g_raw, stopwords)
        share_score = band_score(share, scfg["competition_share_bands"])
        comp = min(rev_score, share_score) if agg == "min" else rev_score
        margin_score = band_score(res["net_margin"], scfg["margin_bands"])
        metric = scfg.get("differentiation_metric", "price_cv")
        if metric == "niche_rate":
            floor = scfg.get("niche_rating_floor", 4.3)
            hits = sum(1 for x in g_raw if x["rating"] >= floor and x["reviews"] < med_rev)
            diff_val = hits / len(g_raw)
            diff = band_score(diff_val, scfg["diff_niche_bands"])
            diff_txt = f"niche率 {diff_val:.0%}（评分≥{floor} 且评论低于品类中位）"
        else:
            prices = [x["price"] for x in g_clean]
            mean_p = sum(prices) / len(prices) if prices else 0.0
            cv = (math.sqrt(sum((p - mean_p) ** 2 for p in prices) / len(prices)) / mean_p) if mean_p else 0.0
            diff_val = cv
            diff = band_score(cv, scfg["diff_cv_bands"], default=2)
            diff_txt = f"价格变异系数 CV {cv:.2f}（代表池 n={len(prices)}）"
        dims = {
            "demand": demand,
            "competition": comp,
            "margin": margin_score,
            "differentiation": diff,
            "logistics": manual.get("logistics", {}).get(cat),
            "supply": manual.get("supply", {}).get(cat),
        }
        if dims["logistics"] is None or dims["supply"] is None:
            raise SystemExit(f"[配置] 类目 {cat} 缺人工维度分（logistics/supply），请在 scorecard.manual_scores 补齐")
        matrix[cat] = dims
        basis[cat] = {
            "n_raw": len(g_raw), "n_clean": len(g_clean),
            "med_sold": round(med_sold, 1), "med_rev": round(med_rev, 0),
            "top_brand": top_brand, "brand_share": round(share, 2),
            "rev_score": rev_score, "share_score": share_score,
            "diff_metric": metric, "diff_value": round(diff_val, 3), "diff_txt": diff_txt,
        }
        bad = [k for k, v in dims.items() if v < veto_floor]
        if bad:
            vetoed[cat] = bad
    return matrix, basis, vetoed


def weighted_scores(matrix, weights):
    return {c: round(sum(weights[k] * v for k, v in dims.items()), 3)
            for c, dims in matrix.items()}


def topsis(matrix, weights):
    """与课程程序库 sel_scorecard.py 同口径的四步法 TOPSIS。"""
    cats = list(matrix)
    keys = list(weights)
    if not cats:
        return {}
    X = [[matrix[c][k] for k in keys] for c in cats]
    w = [weights[k] for k in keys]
    norm = [math.sqrt(sum(row[j] ** 2 for row in X)) or 1.0 for j in range(len(keys))]
    V = [[row[j] / norm[j] * w[j] for j in range(len(keys))] for row in X]
    ideal = [max(col) for col in zip(*V)]
    anti = [min(col) for col in zip(*V)]
    out = {}
    for i, c in enumerate(cats):
        d_pos = math.sqrt(sum((V[i][j] - ideal[j]) ** 2 for j in range(len(keys))))
        d_neg = math.sqrt(sum((V[i][j] - anti[j]) ** 2 for j in range(len(keys))))
        out[c] = round(d_neg / (d_pos + d_neg), 3) if (d_pos + d_neg) else 0.0
    return out


# ============================================== 第 7 层 三重验证
def stage5_validate(cfg, hardcalc_pass, matrix, candidates, pool_clean_by_cat):
    """① 双口径互证（加权 vs TOPSIS）；② 权重扰动 ±jitter × N 次；
    ③ bootstrap 有放回重抽清洗池 × N 次：重算四个自动维度 → 短板否决 → 排名，
    输出 P(第1名) 与 P(被否决)。人工维度在重抽中保持不变（它们不来自样本）。"""
    val = cfg["validation"]
    scfg = cfg["scorecard"]
    weights = scfg["weights"]
    dim_names = list(weights)
    hc = cfg["hardcalc"]
    overhead = sum(hc["overhead"].values())
    tiers = hc["fba_tiers"]
    manual_log = scfg["manual_scores"].get("logistics", {})
    manual_sup = scfg["manual_scores"].get("supply", {})
    stopwords = set(cfg["filter"].get("brand_stopwords", []))
    metric = scfg.get("differentiation_metric", "price_cv")

    # ① 双口径互证
    ws = weighted_scores(matrix, weights)
    ts = topsis(matrix, weights)
    rank_w = {c: i + 1 for i, c in enumerate(
        sorted(candidates, key=lambda c: (-ws[c], c)))}
    rank_t = {c: i + 1 for i, c in enumerate(
        sorted(candidates, key=lambda c: (-ts.get(c, 0), c)))}

    # ② 权重扰动
    rng = random.Random(val.get("perturb_seed", 7))
    trials = val.get("perturb_trials", 2000)
    jitter = val.get("perturb_jitter", 0.5)
    top_base = rank_w and min(candidates, key=lambda c: rank_w[c])
    flips = 0
    for _ in range(trials):
        w2 = [weights[k] * rng.uniform(1 - jitter, 1 + jitter) for k in dim_names]
        s = sum(w2)
        w2 = [x / s for x in w2]
        scores = [sum(w2[j] * matrix[c][dim_names[j]] for j in range(len(dim_names)))
                  for c in candidates]
        best = max(range(len(candidates)), key=lambda i: scores[i]) if candidates else -1
        if candidates and candidates[best] != top_base:
            flips += 1
    perturb_rate = round(flips / trials, 4) if trials else 0.0

    # ③ bootstrap（含否决复评，与答辩表13同结构）
    def rescore(cat, sample):
        prices = sorted(x["price"] for x in sample)
        entry = quantile(prices, hc["entry_price_quantile"])
        cost = hc["procurement_cost"].get(cat, entry * hc["default_cost_ratio"])
        fba = next((t["fee"] for t in tiers if entry <= t["max_price"]), tiers[-1]["fee"])
        margin = (entry - cost - entry * overhead - fba) / entry if entry > 0 else -9.99
        med_sold = quantile(sorted(x["month_sold_est"] for x in sample), 0.5)
        med_rev = quantile(sorted(x["reviews"] for x in sample), 0.5)
        demand = band_score(med_sold, scfg["demand_bands"])
        rev_s = band_score(med_rev, scfg["competition_review_bands"])
        share, _ = brand_share(sample, stopwords)
        share_s = band_score(share, scfg["competition_share_bands"])
        comp = min(rev_s, share_s) if scfg.get("competition_aggregation", "min") == "min" else rev_s
        margin_s = band_score(margin, scfg["margin_bands"])
        if metric == "niche_rate":
            floor = scfg.get("niche_rating_floor", 4.3)
            hits = sum(1 for x in sample if x["rating"] >= floor and x["reviews"] < med_rev)
            diff = band_score(hits / len(sample), scfg["diff_niche_bands"])
        else:
            mean_p = sum(prices) / len(prices) if prices else 0.0
            cv = (math.sqrt(sum((p - mean_p) ** 2 for p in prices) / len(prices)) / mean_p) if mean_p else 0.0
            diff = band_score(cv, scfg["diff_cv_bands"], default=2)
        return {"demand": demand, "competition": comp, "margin": margin_s,
                "differentiation": diff,
                "logistics": manual_log[cat], "supply": manual_sup[cat]}

    brng = random.Random(val.get("bootstrap_seed", 42))
    btrials = val.get("bootstrap_trials", 2000)
    veto_floor = scfg.get("veto_floor", 2)
    tally = {c: {"p1": 0, "veto": 0, "scores": []} for c in hardcalc_pass}
    for _ in range(btrials):
        dims_by_cat = {}
        for cat in hardcalc_pass:
            g = pool_clean_by_cat.get(cat, [])
            if not g:
                continue
            sample = [g[brng.randrange(len(g))] for _ in range(len(g))]
            dims = rescore(cat, sample)
            if any(v < veto_floor for v in dims.values()):
                tally[cat]["veto"] += 1
            else:
                dims_by_cat[cat] = dims
                tally[cat]["scores"].append(weighted_scores({cat: dims}, weights)[cat])
        if dims_by_cat:
            w2 = weighted_scores(dims_by_cat, weights)
            winner = max(w2, key=lambda c: w2[c])
            if winner in tally:
                tally[winner]["p1"] += 1

    boot = {}
    for cat, t in tally.items():
        scores = sorted(t["scores"])
        boot[cat] = {
            "p1": round(t["p1"] / btrials, 3),
            "veto": round(t["veto"] / btrials, 3),
            "median": round(quantile(scores, 0.5), 2) if scores else None,
            "p05": round(quantile(scores, 0.05), 2) if scores else None,
            "p95": round(quantile(scores, 0.95), 2) if scores else None,
        }
    return {"weighted": ws, "topsis": ts, "rank_w": rank_w, "rank_t": rank_t,
            "perturb_rate": perturb_rate, "bootstrap": boot}


# ============================================== 报告
def build_report(cfg, ctx):
    """生成 Markdown 标准化报告：漏斗总览 → 各层明细 → 决策点清单 → 局限。"""
    meta = cfg["meta"]
    hc = cfg["hardcalc"]
    scfg = cfg["scorecard"]
    L = []
    L.append(f"# {cfg['report'].get('title', '选品挖掘标准化报告')}")
    L.append("")
    L.append(f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}｜"
             f"平台：{meta['platform']}｜大类：{meta['category_tree']}")
    L.append(f"> 口径声明：数据来源={meta['data_source']}；采集日期={meta['run_date']}；"
             "未人工核对的数据一律不入池。数据商快照存在滞后，一切以官网核对值为准。")
    L.append(f"> 卖家画像：{meta['persona']}")
    L.append("")

    # 漏斗总览
    f = ctx["funnel"]
    L.append("## 一、七层漏斗总览")
    L.append(md_table(
        ["层", "筛什么", "本报告中的进→出", "执行方"],
        [
            ["1", "类目初筛（六条标准）", f"{f['verdict_excluded']} 个类目排除在 config 留痕，保留 {f['verdict_kept']} 个", "人工判定 → 本工具落地"],
            ["2", "数据采集", f"上游人工层（授权数据商导出，本池 {f['l4_in']} 条为核对后入池数）", "人工（SOP）"],
            ["3", "官网逐条核对", "上游人工层（死链剔除、快照修正；未核不入池）", "人工（SOP）"],
            ["4", "商品清洗", f"{f['l4_in']} → {f['l4_out']}（剔 {f['l4_removed']}：R1电子 {f['r1']}、R2大件 {f['r2']}、R3变体 {f['r3']}）", "本工具"],
            ["5", "三项硬算", f"{f['l5_in']} 个类目 → {f['l5_pass']} 个过线（出局：{f['l5_dead']}）", "本工具"],
            ["6", "六维评分+短板否决", f"{f['l6_in']} 个候选 → 冠军 {f['champion']}", "本工具"],
            ["7", "三重验证", f"扰动翻转 {f['perturb']}；bootstrap 详见下表", "本工具"],
        ]))
    L.append("")

    # 类目判定
    L.append("## 二、类目判定留痕（第 1 层，人工判定写进 config）")
    verdicts = cfg["filter"]["verdicts"]
    rows = [[k, "A 保留", "进入数据池"] for k in verdicts.get("kept", [])]
    for e in verdicts.get("excluded", []):
        rows.append([e.get("name", ""), f"{e.get('grade', 'C')} 排除/待定",
                     f"{e.get('rules', '')}：{e.get('reason', '')}"])
    L.append(md_table(["类目", "判定", "理由"], rows))
    L.append("")

    # 硬算
    L.append("## 三、三项硬算明细（第 5 层，生死线）")
    rows = []
    for r in ctx["hardcalc"]:
        verdict = "过线" if r["verdict"] == "PASS" else "出局"
        if r.get("gray_zone"):
            verdict += "（踩线）"
        if r["verdict"] == "FAIL":
            verdict = ("容量✗" if not r["capacity_ok"] else "") + ("毛利✗" if not r["margin_ok"] else "")
        rows.append([r["subcat"], f"{r['n_raw']}→{r['n']}", f"${r['median_price']:.2f}", f"${r['entry_price']:.2f}",
                     f"${r['procurement_cost']:.2f}", f"${r['fba_fee']:.2f}",
                     f"{r['net_margin']:.1%}",
                     f"{r['capacity_total_units']}×{hc.get('capacity_share', 0.2):.0%}={r['capacity_at_share']}",
                     verdict])
    L.append(md_table(["类目", "全池→代表池", "中位价", "切入价(75分位)", "采购成本", "FBA档费",
                       "净毛利率", "容量校验(全池月销×可得份额)", "判定"], rows))
    L.append("")
    ov = hc["overhead"]
    L.append(f"说明：净毛利 = (切入价 − 采购 − 切入价×(头程{ov['first_freight']:.0%}+佣金{ov['commission']:.0%}"
             f"+广告{ov['ads']:.0%}+退货{ov['returns']:.0%}) − FBA档费) ÷ 切入价。"
             f"两条线：低于硬底线 {hc.get('margin_hard_floor', 0.10):.0%} 直接出局；"
             f"{hc.get('margin_hard_floor', 0.10):.0%}~{hc['margin_warning_line']:.0%} 为“踩线存活”"
             f"（毛利分只有 2 分，不否决但基本垫底）。"
             f"采购成本：{'、'.join(f'{k}=${v:.2f}(1688实价)' for k, v in hc.get('procurement_cost', {}).items()) or '无实价类目'}，"
             f"其余按售价 × {hc['default_cost_ratio']:.0%} 默认假设（换用 1688 实价可翻案，本项目猫项圈即因此从 3.6% 翻到 20.5%）。"
             "容量按“核对全池”计：清洗剔的是重复代表款与违禁款，不减市场总量。")
    L.append("")

    # 六维
    L.append("## 四、六维评分与打分依据（第 6 层）")
    weights = scfg["weights"]
    dim_labels = {"demand": "需求", "competition": "竞争", "margin": "毛利",
                  "differentiation": "差异化", "logistics": "物流", "supply": "供应链"}
    header = ["候选"] + [f"{dim_labels[k]}({weights[k]:.0%})" for k in weights] + ["加权", "否决"]
    rows = []
    for cat in sorted(ctx["matrix"]):
        d = ctx["matrix"][cat]
        row = [cat] + [d[k] for k in weights]
        row.append(ctx["val"]["weighted"].get(cat, "-"))
        row.append("——" if cat not in ctx["vetoed"] else f"✗ {ctx['vetoed'][cat]}")
        rows.append(row)
    L.append(md_table(header, rows))
    L.append("")
    rows = []
    for cat, b in sorted(ctx["basis"].items()):
        rows.append([cat, f"全池{b['n_raw']}/代表池{b['n_clean']}", b["med_sold"],
                     b["med_rev"], f"{b['top_brand']}({b['brand_share']:.0%})",
                     f"评论{b['rev_score']}/集中度{b['share_score']}", b["diff_txt"]])
    L.append(md_table(["类目", "样本", "月销中位", "评论中位", "头部品牌(份额)",
                       "竞争分构成", "差异化依据"], rows))
    L.append("")
    L.append(f"短板否决：任一维 < {scfg.get('veto_floor', 2)} 分直接淘汰。"
             "人工维度依据——物流合规：" + scfg.get("manual_basis", {}).get("logistics", "") +
             "；供应链可控：" + scfg.get("manual_basis", {}).get("supply", "") + "。")
    L.append("")

    # 验证
    L.append("## 五、三重验证（第 7 层，证明第一不是运气）")
    val = ctx["val"]
    rank_w = val["rank_w"]
    rank_t = val["rank_t"]

    def _b(v):
        return "-" if v is None else v

    rows = []
    for cat in sorted(rank_w, key=lambda c: rank_w[c]):
        b = val["bootstrap"].get(cat, {})
        rows.append([cat, val["weighted"][cat], rank_w[cat], val["topsis"].get(cat, "-"),
                     rank_t.get(cat, "-"), _b(b.get("median")),
                     f"[{_b(b.get('p05'))}, {_b(b.get('p95'))}]",
                     f"{b.get('p1', 0):.1%}", f"{b.get('veto', 0):.1%}"])
    for cat in sorted(ctx["vetoed"]):
        b = val["bootstrap"].get(cat, {})
        if b:
            rows.append([f"{cat}（第6层否决：{', '.join(ctx['vetoed'][cat])}）",
                         "-", "-", "-", "-", _b(b.get("median")),
                         f"[{_b(b.get('p05'))}, {_b(b.get('p95'))}]",
                         f"{b.get('p1', 0):.1%}", f"{b.get('veto', 0):.1%}"])
    L.append(md_table(["候选", "加权得分", "加权排名", "TOPSIS", "TOPSIS排名",
                       "bootstrap中位分", "5%–95%区间", "P(第1名)", "P(被否决)"], rows))
    L.append("")
    L.append(f"权重扰动 ±{cfg['validation'].get('perturb_jitter', 0.5):.0%} × "
             f"{cfg['validation'].get('perturb_trials', 2000)} 次：冠军被翻转概率 "
             f"{val['perturb_rate']:.1%}（高于 "
             f"{cfg['validation'].get('stability_alarm', 0.2):.0%} 即视为不稳，应优先补数据）。")
    both_first = (rank_w and rank_t and
                  min(rank_w, key=rank_w.get) == min(rank_t, key=rank_t.get))
    all_same = (rank_w and rank_t and
                all(rank_w[c] == rank_t[c] for c in rank_w))
    if all_same:
        L.append("双口径互证：加权与 TOPSIS 完全一致 ✓，结论稳健。")
    elif both_first:
        L.append("双口径互证：两法第一名一致 ✓；后位名次有分歧——说明 2–4 名差距小，"
                 "正确动作是触发“初排前 K 名分层补采后重跑”，而不是硬选（本项目答辩正是这么做的："
                 "初排前四并列 → 补采 29 条 → 终排拉开差距）。")
    else:
        L.append("双口径互证：两法第一名不一致——结论不稳，必须补数据后重跑。")
    L.append("")

    # 决策点
    L.append("## 六、决策点清单（这个流程里所有“人拍板”的地方，改这里就换打法）")
    L.append(md_table(["决策点", "当前取值", "在哪改"], [
        ["六维权重", "、".join(f"{dim_labels[k]}{weights[k]:.0%}" for k in weights), "[scorecard.weights]"],
        ["短板否决线", f"任一维 < {scfg.get('veto_floor', 2)} 淘汰", "[scorecard.veto_floor]"],
        ["切入价", f"类目价格 {hc['entry_price_quantile']:.0%} 分位", "[hardcalc.entry_price_quantile]"],
        ["毛利警戒线", f"{hc['margin_warning_line']:.0%}", "[hardcalc.margin_warning_line]"],
        ["容量锚点", f"目标月销 {hc['target_month_sales']} 件 × 可得份额 {hc.get('capacity_share', 0.15):.0%}", "[hardcalc]"],
        ["采购成本", f"{'、'.join(f'{k}=${v:.2f}(1688实价)' for k, v in hc.get('procurement_cost', {}).items()) or '无'}；其余 售价×{hc['default_cost_ratio']:.0%}", "[hardcalc.procurement_cost]"],
        ["清洗关键词", f"电子 {len(cfg['cleaning'].get('electronic_keywords', []))} 个 / 大件 {len(cfg['cleaning'].get('oversize_keywords', []))} 个", "[cleaning]"],
        ["人工维度打分", "物流/供应链每类目一档（依据见上）", "[scorecard.manual_scores]"],
        ["类目判定", f"保留 {len(verdicts.get('kept', []))} / 留痕 {len(verdicts.get('excluded', []))} 条", "[filter.verdicts]"],
        ["验证强度", f"扰动 {cfg['validation'].get('perturb_trials', 2000)} 次 / bootstrap {cfg['validation'].get('bootstrap_trials', 2000)} 次", "[validation]"],
    ]))
    L.append("")

    L.append("## 七、局限（写给看报告的人）")
    L.append("1. 每类目样本 3–20 条，中位数不稳——小样本类目的分数置信度低，"
             "流程设计的回应是“初排前 K 名分层补采后重跑”，不要拿第一轮小样本硬下结论。")
    L.append("2. 数据商快照滞后（本项目实测滞后近 5 个月、死链 61.3%）——官网核对不可省，"
             "未核对数据一律不入池。")
    L.append("3. 毛利对采购价极其敏感：默认“售价×25%”只是占位，1688 实价核价（≥3 个报价点）必做。")
    L.append("4. 容量按乐观可得份额判定，回答的是“能不能做”，不是销量承诺。")
    L.append("5. 打分中两个维度是人工输入——工具只保证“在你给的分下算得对”，"
             "不保证打分本身正确（与课程脚本同一句话）。")
    L.append("")
    L.append("## 八、留痕文件索引")
    L.append(md_table(["文件", "内容"], [
        ["1_class_verdicts.csv", "类目判定执行结果（含排除类目）"],
        ["2_cleaning_log.csv", "清洗剔除明细（每条含命中规则与理由）"],
        ["3_cleaned_pool.csv", "清洗后代表款池（后续硬算与评分的输入）"],
        ["4_hardcalc.csv", "8 项硬算原值（切入价/采购/FBA/毛利/容量/判定）"],
        ["5_scorecard.csv", "六维打分矩阵与打分依据"],
        ["6_validation.csv", "三重验证结果（加权/TOPSIS/扰动/bootstrap）"],
        ["report.md", "本报告"],
    ]))
    return "\n".join(L)


# ============================================== 主流程
def run(cfg, input_path, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = read_pool(input_path)
    raw_n = len(rows)

    # 层1 类目判定落地
    in_pool, dropped_l1, kept_names, excluded = stage1_apply(cfg, rows)

    # 层4 清洗
    clean_rows, clean_log = stage2_clean(cfg, in_pool)
    pool_raw_by_cat, pool_clean_by_cat = {}, {}
    for r in in_pool:
        pool_raw_by_cat.setdefault(cat_key(r), []).append(r)
    for r in clean_rows:
        pool_clean_by_cat.setdefault(cat_key(r), []).append(r)
    r1 = sum(1 for x in clean_log if x["rule"] == RULE_R1)
    r2 = sum(1 for x in clean_log if x["rule"] == RULE_R2)
    r3 = sum(1 for x in clean_log if x["rule"] == RULE_R3)

    # 层5 硬算
    hc_results = stage3_hardcalc(cfg, pool_raw_by_cat, pool_clean_by_cat)
    passed = [r["subcat"] for r in hc_results if r["verdict"] == "PASS"]
    dead = [r["subcat"] for r in hc_results if r["verdict"] == "FAIL"]

    # 层6 评分 + 否决
    matrix, basis, vetoed = stage4_score(cfg, hc_results, pool_clean_by_cat, pool_raw_by_cat)
    candidates = [c for c in matrix if c not in vetoed]
    if not candidates:
        raise SystemExit("[结果] 没有类目通过硬算+否决，请检查数据池或放宽 config 阈值")

    # 层7 验证
    val = stage5_validate(cfg, passed, matrix, candidates, pool_clean_by_cat)

    ws = val["weighted"]
    champion = min(candidates, key=lambda c: (-ws[c], c))

    # ---- 写中间文件 ----
    l1_rows = [{"class": k, "verdict": "kept", "rules": "", "reason": ""} for k in kept_names]
    for e in excluded:
        l1_rows.append({"class": e.get("name", ""), "verdict": e.get("grade", "C"),
                        "rules": e.get("rules", ""), "reason": e.get("reason", "")})
    write_csv(out_dir / "1_class_verdicts.csv", l1_rows,
              ["class", "verdict", "rules", "reason"])
    log_fields = REQUIRED_COLUMNS + ["rule", "detail"]
    write_csv(out_dir / "2_cleaning_log.csv", clean_log, log_fields)
    write_csv(out_dir / "3_cleaned_pool.csv", clean_rows, REQUIRED_COLUMNS)
    write_csv(out_dir / "4_hardcalc.csv", hc_results, list(hc_results[0].keys()))
    score_rows = []
    for cat in sorted(matrix):
        row = {"subcat": cat}
        row.update({f"score_{k}": v for k, v in matrix[cat].items()})
        row.update({f"basis_{k}": v for k, v in basis[cat].items()})
        row["weighted"] = ws.get(cat, "")
        row["veto"] = ",".join(vetoed.get(cat, [])) or ""
        score_rows.append(row)
    write_csv(out_dir / "5_scorecard.csv", score_rows, list(score_rows[0].keys()))
    val_rows = []
    for cat in sorted(val["rank_w"], key=lambda c: val["rank_w"][c]):
        b = val["bootstrap"].get(cat, {})
        val_rows.append({
            "candidate": cat, "weighted": ws[cat], "rank_weighted": val["rank_w"][cat],
            "topsis": val["topsis"].get(cat, ""), "rank_topsis": val["rank_t"].get(cat, ""),
            "boot_median": b.get("median", ""), "boot_p05": b.get("p05", ""),
            "boot_p95": b.get("p95", ""), "p_rank1": b.get("p1", ""),
            "p_veto": b.get("veto", ""),
        })
    for cat in sorted(vetoed):
        b = val["bootstrap"].get(cat, {})
        if b:
            val_rows.append({
                "candidate": f"{cat}（否决：{', '.join(vetoed[cat])}）",
                "weighted": "", "rank_weighted": "", "topsis": "", "rank_topsis": "",
                "boot_median": b.get("median") if b.get("median") is not None else "",
                "boot_p05": b.get("p05") if b.get("p05") is not None else "",
                "boot_p95": b.get("p95") if b.get("p95") is not None else "",
                "p_rank1": b.get("p1", ""),
                "p_veto": b.get("veto", ""),
            })
    write_csv(out_dir / "6_validation.csv", val_rows, list(val_rows[0].keys()))

    # ---- 报告 ----
    ctx = {
        "funnel": {
            "verdict_kept": len(kept_names), "verdict_excluded": len(excluded),
            "l1_dropped": len(dropped_l1),
            "l4_in": len(in_pool), "l4_out": len(clean_rows),
            "l4_removed": len(clean_log), "r1": r1, "r2": r2, "r3": r3,
            "l5_in": len(hc_results), "l5_pass": len(passed),
            "l5_dead": "、".join(dead) or "无",
            "l6_in": len(candidates), "champion": f"{champion}（{ws[champion]:.2f}）",
            "perturb": f"{val['perturb_rate']:.1%}",
        },
        "hardcalc": hc_results, "matrix": matrix, "basis": basis,
        "vetoed": vetoed, "val": val,
    }
    report = build_report(cfg, ctx)
    (out_dir / "report.md").write_text(report, encoding="utf-8")

    # ---- 控制台摘要 ----
    print("=" * 64)
    print("七层漏斗执行摘要")
    print("=" * 64)
    print(f"层1 类目判定   保留 {len(kept_names)} / config 留痕排除 {len(excluded)}")
    print(f"层4 清洗       {len(in_pool)} → {len(clean_rows)}（R1电子 {r1} / R2大件 {r2} / R3变体 {r3}）")
    print(f"层5 硬算       {len(hc_results)} 类目 → 过线 {len(passed)}：{passed}")
    print(f"               出局：{dead or '无'}")
    print(f"层6 评分       候选 {candidates}")
    for cat in sorted(val["rank_w"], key=lambda c: val["rank_w"][c]):
        b = val["bootstrap"].get(cat, {})
        print(f"               {cat:<14} 加权 {ws[cat]:.2f}  TOPSIS {val['topsis'].get(cat, '-')}  "
              f"P(第1) {b.get('p1', 0):.1%}  P(否决) {b.get('veto', 0):.1%}")
    for cat in sorted(vetoed):
        b = val["bootstrap"].get(cat, {})
        if b:
            print(f"               {cat:<14} 否决（{', '.join(vetoed[cat])}）  P(否决) {b.get('veto', 0):.1%}")
    print(f"层7 验证       扰动翻转率 {val['perturb_rate']:.1%}")
    print(f"冠军           {champion}")
    print(f"报告           {out_dir / 'report.md'}")
    return champion
