#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
config.py —— 选品决策工具的全部可配置参数

设计原则（对应老师答辩意见「流程标准化」）:
  项目阶段中所有「人工拍板」的决策, 在工具中全部显式化为参数, 并给出
  行业典型默认值（默认值 = 宠物用品案例的实战口径, 可追溯至数据来源台账）。
  换任何品类/任何商家, 只需调整参数或上传新数据, 流水线本身不用改。

参数分五组:
  A 经营假设   费率/目标/份额 —— 商家自己的生意账
  B 筛选阈值   毛利警戒线/否决线/清洗规则 —— 风险偏好
  C 评分体系   六维权重与分档锚点 —— 策略定位
  D 数据口径   容量估算假设/实价映射 —— 数据可信度
  E 验证参数   bootstrap 次数/种子 —— 稳定性检验
"""
from dataclasses import dataclass, field, asdict
import json


@dataclass
class SelectionConfig:
    # ---------------- A 经营假设 ----------------
    target_units: int = 100            # 目标月销量(件) —— 商家自己的经营目标
    share_tiers: list = field(default_factory=lambda: [0.05, 0.10, 0.15])  # 份额三档敏感性
    head_freight: float = 0.08         # 头程运费占售价比例
    commission: float = 0.15           # 平台佣金
    ad_ratio: float = 0.12             # 广告费占售价比例
    return_rate: float = 0.03          # 退货损耗摊销
    fba_tiers: list = field(default_factory=lambda: [[12, 3.5], [25, 4.5], [40, 5.5], [999999, 7.0]])
    # FBA 履约费按价格档: [价格上沿, 费用$], 小件标准件口径(行业典型假设)

    # ---------------- B 筛选阈值 ----------------
    margin_warning: float = 0.15       # 毛利 3 分及格锚点(课件口径); 否决线=veto_threshold 维度分
    veto_threshold: int = 2            # 短板否决: 任一维度 < 2 分出局(课件规则)
    purchase_ratio: float = 0.25       # 采购成本占售价的默认假设(未提供实价时)
    # 清洗规则
    clean_mode: str = "auto"           # auto=按规则重跑; reuse=沿用数据中已有的清洗标记
    electronic_keywords: list = field(default_factory=lambda: [
        "电子", "电动", "充电", "插电", "电池", "喂食器", "饮水机", "摄像头",
        "electric", "battery", "automatic", "smart", "camera", "fountain"])
    bulky_keywords: list = field(default_factory=lambda: [
        "浴缸", "泳池", "狗屋", "围栏", "笼子", "猫砂盆", "tub", "pool", "house",
        "cage", "crate", "litter box"])
    variant_dedupe: bool = True        # 变体去重: 评论数+评分+上架时间全同视为同款, 保月销最高

    # ---------------- C 评分体系 ----------------
    weights: dict = field(default_factory=lambda: {
        "需求规模": 0.15, "竞争强度": 0.25, "毛利空间": 0.25,
        "差异化空间": 0.20, "物流合规": 0.10, "供应链可控": 0.05})
    # 分档锚点: 每项为 [(阈值, 得分), ...] 降序排列, 未命中任何档取 1 分(diff 例外取 2, 与实战口径一致)
    demand_bins: list = field(default_factory=lambda: [[200, 5], [100, 4], [50, 3], [20, 2]])   # 月销中位数(件)↑
    conc_bins: list = field(default_factory=lambda: [[0.3, 5], [0.5, 4], [0.7, 3], [0.85, 2]])  # 头部集中度↓
    rev_bins: list = field(default_factory=lambda: [[500, 5], [2000, 4], [3000, 3], [10000, 2]])  # 评论数中位↓
    margin_bins: list = field(default_factory=lambda: [[0.25, 5], [0.20, 4], [0.15, 3], [0.10, 2]])  # 净毛利率↑
    diff_bins: list = field(default_factory=lambda: [[0.45, 5], [0.30, 4], [0.15, 3]])          # 价格CV↑(默认2)
    logistics_score: int = 3           # 物流合规默认分: CSV未提供逐类目评分时使用
    supply_score: int = 3              # 供应链可控默认分: CSV未提供逐类目评分时使用
    category_logistics: dict = field(default_factory=dict)  # 可按类目覆盖的人工评分
    category_supply: dict = field(default_factory=dict)     # 可按类目覆盖的人工评分
    entry_percentile: float = 0.75     # 切入价分位(差异化定位, 0.5=拼底价 0.75=中上位)

    # ---------------- D 数据口径 ----------------
    top_share_assumption: float = 0.30  # 头部样本占类目销量比例(容量区间反推用, 行业经验假设)
    real_cost: dict = field(default_factory=lambda: {"cat collars": 1.10})  # 已核实品类采购实价($)
    currency_rate: float = 7.2          # 采购报价币种->USD 汇率(填写实价时人工换算, 工具按USD输入)

    # ---------------- E 验证参数 ----------------
    n_boot: int = 2000
    boot_seed: int = 42
    sensitivity_jitter: float = 0.5     # 权重扰动幅度 ±50%

    # ---------------- 校验与序列化 ----------------
    def __post_init__(self):
        assert abs(sum(self.weights.values()) - 1.0) < 1e-9, "六维权重之和必须为 1"
        assert 0 < self.entry_percentile < 1, "切入价分位须在 (0,1)"
        assert self.share_tiers and all(0 < s < 1 for s in self.share_tiers), "份额档须在 (0,1)"

    def fee_rate_sum(self) -> float:
        return self.head_freight + self.commission + self.ad_ratio + self.return_rate

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            return cls(**json.load(f))
