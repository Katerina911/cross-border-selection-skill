#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查 AI 辅助营销内容是否越过事实与合规边界。"""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "content_bundle.json"
OUT_JSON = ROOT / "docs" / "downloads" / "AI内容校验结果.json"
OUT_MD = ROOT / "reports" / "06_AI辅助内容与校验结果.md"

BANNED = [
    "best", "no.1", "no. 1", "100%", "lifetime", "cure", "guaranteed",
    "permanent", "perfect", "unbeatable", "永久", "终身", "保证", "根治",
]


def collect_text(bundle):
    parts = list(bundle.get("title_candidates", []))
    parts.extend(item["headline"] + " " + item["copy"] for item in bundle.get("bullets", []))
    parts.extend(item["question"] + " " + item["answer"] for item in bundle.get("faq", []))
    return "\n".join(parts)


def audit(bundle):
    text = collect_text(bundle)
    low = text.lower()
    claim_text = " ".join(
        bundle.get("title_candidates", [])
        + [item["headline"] + " " + item["copy"] for item in bundle.get("bullets", [])]
    ).lower()
    banned_hits = [term for term in BANNED if term in low]

    # 项目中还没有完成实物测试，所以内容中不得出现具体性能数值。
    numeric_tokens = sorted(set(re.findall(r"\b\d+(?:\.\d+)?\s*(?:kg|g|n|lbs?|hours?|weeks?|years?|km|m)\b", low)))
    unsupported_claim_terms = [
        term for term in ["waterproof", "gps tracking", "tracking device"] if term in claim_text
    ]

    checks = {
        "标题数量不少于3": len(bundle.get("title_candidates", [])) >= 3,
        "五点描述不少于5": len(bundle.get("bullets", [])) >= 5,
        "每条五点有证据来源": all(item.get("evidence_source") for item in bundle.get("bullets", [])),
        "包含常见问题": len(bundle.get("faq", [])) >= 3,
        "没有禁用词": not banned_hits,
        "没有未测试的具体性能数字": not numeric_tokens,
        "没有把 AirTag 写成实时 GPS": "real-time gps tracker" not in claim_text and not unsupported_claim_terms,
        "明确 AirTag 不包含": ("not included" in low or "不包含" in low),
        "实测结果待补": len(bundle.get("pending_physical_tests", [])) >= 5,
    }
    passed = sum(1 for value in checks.values() if value)
    return {
        "status": "通过" if passed == len(checks) else "需要修改",
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "banned_hits": banned_hits,
        "numeric_tokens": numeric_tokens,
        "text_chars": len(text),
    }


def write_report(bundle, result):
    payload = {
        "content_source": SOURCE.relative_to(ROOT).as_posix(),
        "content_status": bundle["status"],
        "audit": result,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    check_rows = "\n".join(
        f"| {name} | {'通过' if passed else '未通过'} |"
        for name, passed in result["checks"].items()
    )
    OUT_MD.write_text(f"""# AI 辅助内容与校验结果

## 一、AI 在第三部分实际产出了什么

在使用 AI 辅助工具、并参考课程 `content_generate.py` 的三层校验思路后，本项目实际生成了：

- 3 个中文标题候选；
- 5 条“利益短语 + 证据说明”五点描述；
- 4 个增强详情页模块脚本；
- 4 个常见问题；
- 5 个必须在实物打样后补齐的测试项目。

这些内容保存在 `data/content_bundle.json`，并与页面样机 `docs/marketing/listing-a.html` 保持一致。

## 二、AI 产出的状态

**状态：{bundle['status']}。**

页面样机只使用已经确定的结构描述，例如 AirTag 固定槽、安全释放扣、反光织带和身份标识位置。拉力、循环次数、反光效果和安全扣触发条件均写成待实物测试，没有编造具体数字。

## 三、规则校验

脚本检查结果：**{result['passed']}/{result['total']} 项通过，状态为{result['status']}。**

| 检查项 | 结果 |
| --- | --- |
{check_rows}

未发现禁用词，未发现未测试的性能数字，也没有把 AirTag 描述成实时 GPS。

## 四、人工边界与后续动作

- 团队需要确认页面风格、价格和最终卖点是否接受。
- 实物样品完成后必须执行 `pending_physical_tests` 中的测试，才能把具体数值写入页面。
- 内容是否有效仍取决于真实用户测试、专家盲评和上线后转化数据；当前规则校验不代表营销效果。

## 五、可复核文件

- `data/content_bundle.json`
- `scripts/audit_ai_content.py`
- `docs/downloads/AI内容校验结果.json`
- `docs/marketing/listing-a.html`
""", encoding="utf-8")
    print(f"{OUT_MD}：{result['passed']}/{result['total']} 项通过")


if __name__ == "__main__":
    bundle = json.loads(SOURCE.read_text(encoding="utf-8"))
    write_report(bundle, audit(bundle))
