#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对两个页面样机做可复现的规则化内容审计。

这不是消费者 A/B 测试。它只检查页面是否覆盖了项目计划中的痛点、
证据模块、决策帮助、合规与无依据宣称。
"""

import csv
import json
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "方案 A：耐用与防丢": ROOT / "docs" / "marketing" / "listing-a.html",
    "方案 B：普通低价": ROOT / "docs" / "marketing" / "listing-b.html",
}
OUT_DIR = ROOT / "reports"
DOWNLOAD_DIR = ROOT / "docs" / "downloads"

PAIN_GROUPS = {"durability", "anti-loss"}
PROOF_TYPES = {"webbing", "buckle", "airtag_slot", "reflective", "identity", "test_method"}
DECISION_TYPES = {"proof-grid", "scenario", "comparison", "faq", "cta"}
BANNED_TERMS = ["best", "no.1", "no. 1", "100%", "永久", "终身", "保证", "根治", "医疗"]


class PageAuditParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.texts = []
        self.events = []
        self._skip = 0
        self.disclosed_prototype = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self._skip += 1
        attrs = dict(attrs)
        for name in ("data-proof", "data-pain", "data-decision", "data-claim", "data-disclosure"):
            if name in attrs:
                self.events.append((name, attrs[name]))
        if attrs.get("data-disclosure") == "prototype":
            self.disclosed_prototype = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.texts.append(data.strip())


def audit_page(path):
    parser = PageAuditParser()
    parser.feed(path.read_text(encoding="utf-8"))
    visible = " ".join(parser.texts).lower()

    proofs = {value for name, value in parser.events if name == "data-proof"}
    pains = {value for name, value in parser.events if name == "data-pain"}
    decisions = {value for name, value in parser.events if name == "data-decision"}
    unsupported = sum(1 for name, value in parser.events
                      if name == "data-claim" and value == "unsupported")
    banned_hits = [term for term in BANNED_TERMS if term in visible]

    evidenced_proofs = proofs & PROOF_TYPES
    # generic 只算半个弱证据，避免把“写了耐用”误当成有证据。
    evidence_units = len(evidenced_proofs) + (0.5 if "generic" in proofs else 0)
    covered_pains = pains & PAIN_GROUPS
    covered_decisions = decisions & DECISION_TYPES

    pain_score = len(covered_pains) / len(PAIN_GROUPS) * 25
    evidence_score = min(1.0, evidence_units / len(PROOF_TYPES)) * 30
    decision_score = len(covered_decisions) / len(DECISION_TYPES) * 25
    compliance_score = max(
        0,
        20 - len(banned_hits) * 10 - unsupported * 8 - (0 if parser.disclosed_prototype else 5),
    )
    total = pain_score + evidence_score + decision_score + compliance_score

    return {
        "file": path.relative_to(ROOT).as_posix(),
        "pain_groups": sorted(covered_pains),
        "pain_score": round(pain_score, 1),
        "proof_types": sorted(evidenced_proofs),
        "evidence_units": evidence_units,
        "evidence_score": round(evidence_score, 1),
        "decision_elements": sorted(covered_decisions),
        "decision_score": round(decision_score, 1),
        "banned_hits": banned_hits,
        "unsupported_claims": unsupported,
        "prototype_disclosure": parser.disclosed_prototype,
        "compliance_score": round(compliance_score, 1),
        "total_score": round(total, 1),
        "text_chars": len(visible),
    }


def write_outputs(results):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "method": "规则化内容审计，不是消费者 A/B 测试",
        "weights": {"痛点覆盖": 25, "证据密度": 30, "决策帮助": 25, "合规与真实性": 20},
        "results": results,
    }
    json_path = DOWNLOAD_DIR / "页面内容审计结果.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    csv_path = OUT_DIR / "05_页面内容审计结果.csv"
    fieldnames = [
        "page", "pain_groups", "pain_score", "proof_types", "evidence_score",
        "decision_elements", "decision_score", "banned_hits", "unsupported_claims",
        "prototype_disclosure", "compliance_score", "total_score", "text_chars",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for name, result in results.items():
            writer.writerow({
                "page": name,
                "pain_groups": "、".join(result["pain_groups"]),
                "pain_score": result["pain_score"],
                "proof_types": "、".join(result["proof_types"]),
                "evidence_score": result["evidence_score"],
                "decision_elements": "、".join(result["decision_elements"]),
                "decision_score": result["decision_score"],
                "banned_hits": "、".join(result["banned_hits"]),
                "unsupported_claims": result["unsupported_claims"],
                "prototype_disclosure": "是" if result["prototype_disclosure"] else "否",
                "compliance_score": result["compliance_score"],
                "total_score": result["total_score"],
                "text_chars": result["text_chars"],
            })

    md_path = OUT_DIR / "05_页面样机与内容审计结果.md"
    a = results["方案 A：耐用与防丢"]
    b = results["方案 B：普通低价"]
    md_path.write_text(f"""# 页面样机与规则化内容审计结果

## 一、实际完成了什么

本项目把第三部分营销方案中的“页面怎么改”做成了两个可打开的概念页面样机：

- 方案 A：完整商品详情页。首屏包含品牌页头、4 张商品图、价格、颜色和购物入口；向下依次是夜间场景、AirTag 固定仓、安全释放扣、反光、身份标识、测试方法、对照表、三步佩戴、设计规格和常见问题。
- 方案 B：普通低价对照页。保留价格、颜色、可调节和铃铛等基础信息，但缺少完整防丢场景、可复现说明和购买前决策模块。

同时使用脚本对两套样机执行规则化内容审计。该审计只比较页面是否覆盖计划中的痛点、证据、决策帮助和合规要求，**不是消费者 A/B 测试，也没有产生真实转化数据**。

## 二、审计方法

评分共 100 分：

| 维度 | 权重 | 判断内容 |
| --- | ---: | --- |
| 痛点覆盖 | 25 | 是否同时覆盖耐用性与防丢需求 |
| 证据密度 | 30 | 是否包含织带、扣具、AirTag 槽、反光、身份标识和测试方法等证据模块 |
| 决策帮助 | 25 | 是否包含标准结构、场景、对比、FAQ 和行动入口 |
| 合规与真实性 | 20 | 是否出现禁用词、无依据宣称，以及是否标明概念样机 |

## 三、运行结果

| 页面 | 痛点覆盖 | 证据密度 | 决策帮助 | 合规与真实性 | 总分 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 方案 A：耐用与防丢 | {a['pain_score']} | {a['evidence_score']} | {a['decision_score']} | {a['compliance_score']} | **{a['total_score']}** |
| 方案 B：普通低价 | {b['pain_score']} | {b['evidence_score']} | {b['decision_score']} | {b['compliance_score']} | **{b['total_score']}** |

具体发现：

- 方案 A 覆盖 2 类痛点、6 类证据模块和 5 类决策帮助；未发现禁用词或无依据性能数字。页面图片与交互用于呈现商品，不代表已有真实实物照片或真实订单。
- 方案 B 只覆盖耐用性描述，缺少 AirTag、身份找回和可复现测试；“耐用材料”属于没有证据的宣称。
- 这个结果表明方案 A 更符合**项目事先确定的信息标准**，不能证明真实用户一定更喜欢或转化更高。

## 四、仍未执行的真实验证

以下部分仍只有设计，没有伪造结果：

1. 每组至少 30 人的页面模拟评价，没有实际招募参与者。
2. 至少 3 名从业者的专家盲评，没有实际邀请专家。
3. 真实店铺 A/B、广告 ROI、转化率和 GPM，没有实际店铺与投放预算。

## 五、可复核文件

- `docs/marketing/listing-a.html`
- `docs/marketing/listing-b.html`
- `docs/marketing/assets/`（概念商品图）
- `docs/marketing/marketing.js`（图库与样机交互）
- `docs/downloads/页面内容审计结果.json`
- `reports/05_页面内容审计结果.csv`
- `scripts/audit_marketing_pages.py`
""", encoding="utf-8")
    print(md_path)
    print(f"方案 A：{a['total_score']}；方案 B：{b['total_score']}")


if __name__ == "__main__":
    write_outputs({name: audit_page(path) for name, path in PAGES.items()})
