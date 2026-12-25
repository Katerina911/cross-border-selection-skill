#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app.py —— 跨境电商快消品标准化选品决策工具（网页界面）

运行: streamlit run app.py
定位: 把《智能贸易》项目二使用过的选品流程整理为可复用工具。
流程: 数据导入、清洗、类目汇总、关键测算、六维评分、稳定性验证与导出。
"""
import io
import os
import sys
import json

import pandas as pd
import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from engine import SelectionConfig, funnel  # noqa: E402

st.set_page_config(page_title="跨境电商选品决策工具", layout="wide")

# ---------------------------------------------------------------- 页头
st.title("跨境电商选品决策工具")
st.caption("《智能贸易》项目二配套工具 ｜ 数据须经官方接口、授权服务商或公开页面人工核对后使用")

with st.expander("这个工具怎么用", expanded=False):
    st.markdown(
        "准备一份按商品整理的 CSV，工具会按同一套规则完成：\n\n"
        "1. **数据清洗**——剔带电电子、剔高物流大件、同款变体去重\n"
        "2. **类目汇总**——价格带 / 月销 / 集中度 / 评论壁垒 / 价格离散度\n"
        "3. **关键测算**——市场容量、净毛利（费率可配）和评论门槛\n"
        "4. **六维评分**——分档打分、短板否决和加权 / TOPSIS 两种排序\n"
        "5. **稳定性验证**——bootstrap 有放回重抽 + 权重扰动敏感性\n\n"
        "卖家的目标、费率、权重和阈值都在左侧修改，并会随结果一起保存。"
        "CSV 可选提供 `logistics_score`、`supply_score`、`purchase_cost_usd` 三列；"
        "不提供时使用本页设置的默认值。")

# ---------------------------------------------------------------- 侧栏：数据与参数
st.sidebar.header("① 数据来源")
PRESETS = {
    "内置案例一：宠物用品（89 条）": "data/pet_pool_89.csv",
    "内置案例二：家居消耗品（40 条）": "examples/home_consumables_us/input_pool.csv",
}
data_mode = st.sidebar.radio(
    "选择数据", [*PRESETS.keys(), "上传自己的 CSV"],
    help="CSV 格式见 data/data_template.csv")
upload = None
if data_mode.startswith("上传"):
    upload = st.sidebar.file_uploader("上传 CSV（UTF-8）", type=["csv"])

st.sidebar.header("② 清洗模式")
clean_mode = st.sidebar.radio("清洗方式", ["沿用数据中已验证的清洗标记（若有）", "按规则重新清洗"],
                              index=0)

st.sidebar.header("③ 参数配置（默认=项目实战口径）")

with st.sidebar.expander("经营假设", expanded=False):
    c_target = st.number_input("目标月销量（件）", 1, 100000, 100, step=10)
    c_shares = st.multiselect("份额敏感性档位", [0.05, 0.08, 0.10, 0.15, 0.20], default=[0.05, 0.10, 0.15],
                              format_func=lambda x: f"{x:.0%}")
    c_freight = st.slider("头程运费占售价", 0.0, 0.30, 0.08, 0.01, format="%.0%")
    c_commission = st.slider("平台佣金", 0.0, 0.30, 0.15, 0.01, format="%.0%")
    c_ad = st.slider("广告费占售价", 0.0, 0.30, 0.12, 0.01, format="%.0%")
    c_return = st.slider("退货损耗占售价", 0.0, 0.20, 0.03, 0.01, format="%.0%")

with st.sidebar.expander("六维评分权重（合计须为 100%）", expanded=False):
    w_names = ["需求规模", "竞争强度", "毛利空间", "差异化空间", "物流合规", "供应链可控"]
    w_defaults = {"需求规模": 15, "竞争强度": 25, "毛利空间": 25, "差异化空间": 20, "物流合规": 10, "供应链可控": 5}
    w_vals = {k: st.slider(k, 0, 60, w_defaults[k], 1, format="%d%%") for k in w_names}
    st.caption(f"当前合计：{sum(w_vals.values())}%（不为 100% 时运行前会提示）")

with st.sidebar.expander("筛选阈值与定位", expanded=False):
    c_margin = st.slider("毛利 3 分及格锚点（课件警戒线）", 0.0, 0.40, 0.15, 0.01, format="%.0%")
    c_veto = st.slider("短板否决线（任一维低于该分出局）", 1, 3, 2)
    c_entry = st.slider("切入价分位（0.5=拼底价 / 0.75=差异化中上位）", 0.30, 0.95, 0.75, 0.05)
    c_purchase = st.slider("默认采购成本占售价（无实价时）", 0.05, 0.60, 0.25, 0.05, format="%.0%")

with st.sidebar.expander("验证参数", expanded=False):
    c_boot = st.select_slider("bootstrap 重抽次数", [500, 1000, 2000, 5000], 2000)
    c_seed = st.number_input("随机种子", 0, 9999, 42)

run = st.sidebar.button("运行分析", type="primary", use_container_width=True)

# ---------------------------------------------------------------- 组装配置
def build_cfg() -> SelectionConfig:
    cfg = SelectionConfig()
    cfg.target_units = int(c_target)
    cfg.share_tiers = c_shares or [0.05, 0.10, 0.15]
    cfg.head_freight, cfg.commission = float(c_freight), float(c_commission)
    cfg.ad_ratio, cfg.return_rate = float(c_ad), float(c_return)
    cfg.clean_mode = "reuse" if clean_mode.startswith("沿用") else "auto"
    cfg.weights = {k: v / 100 for k, v in w_vals.items()}
    cfg.margin_warning = float(c_margin)
    cfg.veto_threshold = int(c_veto)
    cfg.entry_percentile = float(c_entry)
    cfg.purchase_ratio = float(c_purchase)
    cfg.n_boot = int(c_boot)
    cfg.boot_seed = int(c_seed)
    if data_mode == "内置案例一：宠物用品（89 条）":
        # 与项目终评口径一致：物流统一按小件取 5 分，供应链按成熟代工取 3 分。
        cfg.logistics_score = 5
        cfg.supply_score = 3
        cfg.real_cost = {"cat collars": 1.10}
    elif data_mode == "内置案例二：家居消耗品（40 条）":
        cfg.category_logistics = {
            "disposable face towels": 4,
            "washing machine cleaner tablets": 3,
        }
        cfg.category_supply = {
            "disposable face towels": 4,
            "washing machine cleaner tablets": 4,
        }
    return cfg


# ---------------------------------------------------------------- 主区
def hl_hard(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    def paint(row):
        color = "#1F7A50" if row["毛利判定"] == "过线" else "#C0392B"
        return [f"color: {color}; font-weight: bold" if col == "毛利判定" else "" for col in df.columns]
    return df.style.apply(paint, axis=1)


def hl_score(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    def paint(row):
        styles = []
        for col in df.columns:
            if col in ("需求规模", "竞争强度", "毛利空间", "差异化空间", "物流合规", "供应链可控"):
                v = row[col]
                styles.append(f"color: {'#C0392B' if v < 2 else '#1A2230'}; font-weight: {'bold' if v < 2 else 'normal'}")
            elif col == "加权得分":
                styles.append("font-weight: bold; color: #1E4FA8")
            else:
                styles.append("")
        return styles
    return df.style.apply(paint, axis=1)


if not run:
    st.info("在左侧选择案例或上传 CSV，确认参数后点击“运行分析”。")
    st.image("https://img.shields.io/badge/flow-%E6%B8%85%E6%B4%97%E2%86%92%E7%A1%AC%E7%AE%97%E2%86%92%E8%AF%84%E5%88%86%E2%86%92%E9%AA%8C%E8%AF%81-blue")
    st.stop()

try:
    cfg = build_cfg()
    src = PRESETS.get(data_mode, upload)
    with st.spinner("流水线执行中……（bootstrap 2000 次约需 10 秒）"):
        res = funnel.run_all(src, cfg)
except Exception as e:
    st.error(f"运行失败：{e}")
    st.stop()

raw, kept, dropped = res["raw"], res["kept"], res["dropped"]
summary, hard = res["summary"], res["hard"]
score_all, score_final, veto = res["score_all"], res["score_final"], res["veto"]
boot, flip = res["bootstrap"], res["sensitivity_flip"]

# -------- 总览
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["总览", "① 数据清洗", "② 类目汇总", "③ 关键测算", "④ 六维评分与排名", "⑤ 稳定性验证与导出"])

with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("原始样本", f"{len(raw)} 条")
    c2.metric("清洗后保留", f"{len(kept)} 条", f"-{len(dropped)} 剔除")
    c3.metric("候选类目", f"{summary.shape[0]} 个", f"否决 {len(veto)} 个" if veto else None)
    c4.metric("冠军类目", str(score_final.index[0]) if len(score_final) else "—",
              f"加权 {score_final.iloc[0]['加权得分']:.2f}" if len(score_final) else None)
    st.markdown("---")
    funnel_txt = " → ".join([
        f"原始 {len(raw)}", f"清洗后 {len(kept)}", f"类目 {summary.shape[0]}",
        f"过线 {len(score_final)}", f"冠军 {score_final.index[0] if len(score_final) else '—'}"])
    st.markdown(f"### 筛选结果：{funnel_txt}")
    st.markdown(
        "**方法依据**：清洗、容量与毛利规则来自课程方法；"
        "加权评分、TOPSIS 与权重敏感性调用课程程序 sel_scorecard.py，未修改算法。")
    with st.expander("查看当前完整参数配置（JSON）"):
        st.json(cfg.to_dict())

with tab2:
    st.subheader(f"清洗结果：{len(raw)} → {len(kept)}（剔除 {len(dropped)} 条）")
    if len(dropped):
        show_cols = [c for c in ("category", "asin", "price_usd", "leaf_name", "剔除原因") if c in dropped.columns]
        st.dataframe(dropped[show_cols], use_container_width=True, height=280)
    else:
        st.success("没有需要剔除的数据。")
    st.caption("规则：R1 剔带电电子（认证/电池运输受限）· R2 剔高物流大件 · R3 变体去重（同款保留月销最高）。关键词可在侧栏调整。")

with tab3:
    st.subheader("类目级汇总（每类目的真实分布）")
    disp = summary.rename(columns={
        "category": "类目", "n": "样本数", "med_price": "中位价$",
        "entry_price": f"切入价$({cfg.entry_percentile:.0%}分位)", "med_sold": "月销中位(件)",
        "sum_sold": "样本月销合计(件)", "head_share": "头部集中度", "med_rev": "评论数中位", "cv": "价格CV"})
    st.dataframe(disp, use_container_width=True)
    st.caption("头部集中度 = 头部商品月销额占比（越低竞争越分散）；价格 CV = 价格离散度（越高差异化空间越大）。")

with tab4:
    st.subheader("三项关键测算：容量、净毛利与评论门槛")
    st.dataframe(hl_hard(hard), use_container_width=True)
    st.caption("净毛利 = (切入价 − 采购 − 切入价 × 综合费用率 − FBA 配送费) ÷ 切入价；中位价用于对照低价情形。")
    st.markdown("---")
    st.subheader("六维打分矩阵（全部候选）")
    st.dataframe(hl_score(score_all), use_container_width=True)
    if veto:
        st.error("**短板否决（课件规则：任一维 <2 分出局）**")
        for v in veto:
            st.markdown(f"- ✗ **{v['类目']}** → {v['否决维度']}（n={v['样本n']}）")
    st.markdown("---")
    st.subheader("最终排名：加权与 TOPSIS 两种方法")
    st.dataframe(hl_score(score_final), use_container_width=True)
    if flip is not None:
        st.success(f"权重扰动敏感性（±50%×2000 次）：首位「{score_final.index[0]}」被翻转概率 **{flip:.1%}**")
    if (score_final["加权排名"] == score_final["TOPSIS排名"]).all():
        st.caption("加权评分与 TOPSIS 排序一致。")

with tab5:
    st.subheader(f"bootstrap 稳定性（有放回重抽 {cfg.n_boot:,} 次, 含否决规则）")
    st.dataframe(boot, use_container_width=True)
    st.caption("对每个类目的样本有放回重抽后，按同一规则重新评分。P(第1名) 高且 P(被否决) 低，说明排名稳定。"
               "P 值由随机抽样产生，可能因随机种子存在约 ±2 个百分点波动。")
    st.markdown("---")
    st.subheader("导出结果")
    dl1, dl2, dl3, dl4 = st.columns(4)
    for col, label, dfx in [(dl1, "测算表 CSV", hard), (dl2, "评分排名 CSV", score_final.reset_index()),
                            (dl3, "bootstrap CSV", boot), (dl4, "清洗明细 CSV", kept)]:
        buf = io.StringIO()
        dfx.to_csv(buf, index=False, encoding="utf-8-sig")
        col.download_button(label, buf.getvalue(), file_name=label.replace(" ", "_") + ".csv",
                            mime="text/csv", use_container_width=True)

st.sidebar.markdown("---")
st.sidebar.caption("合规说明：本工具不抓取平台数据，只分析用户合法取得的数据。"
                   "使用时请记录数据来源和核对日期。")
