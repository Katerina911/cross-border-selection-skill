#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查主案例、第二案例和关键交付文件是否能复现。"""

import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def assert_close(actual, expected, label, tolerance=0.011):
    if abs(float(actual) - float(expected)) > tolerance:
        raise AssertionError(f"{label}: 实际 {actual}，预期 {expected}")


def verify_pet():
    sys.path.insert(0, str(ROOT))
    from engine import SelectionConfig, funnel

    cfg = SelectionConfig()
    cfg.clean_mode = "reuse"
    cfg.n_boot = 200
    cfg.logistics_score = 5
    cfg.supply_score = 3
    cfg.real_cost = {"cat collars": 1.10}
    result = funnel.run_all(ROOT / "data" / "pet_pool_89.csv", cfg)
    assert len(result["raw"]) == 89
    assert len(result["kept"]) == 66
    first = result["score_final"].iloc[0]
    assert result["score_final"].index[0] == "cat collars"
    assert_close(first["加权得分"], 4.30, "宠物主案例加权得分")
    assert_close(first["TOPSIS接近度"], 0.841, "宠物主案例 TOPSIS")
    print("宠物主案例通过：89 → 66，猫项圈 4.30 / 0.841")


def verify_extra(case_dir, expected_first, expected_score, label):
    config = ROOT / "examples" / case_dir / "config.toml"
    subprocess.run(
        [sys.executable, str(ROOT / "skill" / "run_pipeline.py"), "--config", str(config)],
        check=True,
        cwd=ROOT,
    )
    score_path = ROOT / "examples" / case_dir / "output" / "5_scorecard.csv"
    with score_path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    rows.sort(key=lambda row: float(row["weighted"]), reverse=True)
    if not rows or rows[0]["subcat"] != expected_first:
        raise AssertionError(f"{label}第一名为空或不是 {expected_first}")
    assert_close(rows[0]["weighted"], expected_score, f"{label}第一名得分")
    print(f"{label}通过：{expected_first} {expected_score:.2f} 第一")


def verify_files():
    required = [
        "README.md",
        "SKILL.md",
        "智能贸易项目二_期末报告.docx",
        "智能贸易项目二_期末报告.pdf",
        "presentation/项目二_答辩PPT_原始版.pptx",
        "docs/downloads/项目二_答辩PPT_原始版.pptx",
        "docs/downloads/项目源代码与数据.zip",
        "docs/downloads/项目展示页离线包.zip",
        "docs/downloads/选品数据模板.csv",
        "docs/downloads/页面内容审计结果.json",
        "docs/downloads/AI内容校验结果.json",
        "docs/downloads/页面样机与规则审计.pdf",
        "docs/downloads/营销尽调报告_v2_完整版.pdf",
        "docs/downloads/专家盲评评分卡.csv",
        "docs/marketing/index.html",
        "docs/marketing/listing-a.html",
        "docs/marketing/listing-b.html",
        "data/content_bundle.json",
        "assets/showcase-pet.png",
        "assets/showcase-second-case.png",
        "docs/index.html",
        "reports/05_页面样机与内容审计结果.md",
        "reports/06_AI辅助内容与校验结果.md",
        "reports/07_数据来源与授权说明.md",
        "reports/08_项目过程时间线.md",
        "reports/09_素材与知识产权说明.md",
        "reports/营销尽调报告_v2_完整版.pdf",
        "reports/专家盲评实施包.md",
        "docs/Prompt记录.md",
        "reports/AI使用说明.md",
    ]
    missing = [item for item in required if not (ROOT / item).exists()]
    if missing:
        raise AssertionError(f"缺少交付文件：{missing}")
    print("主要交付文件齐全")


def verify_marketing_outputs():
    page_path = ROOT / "docs" / "downloads" / "页面内容审计结果.json"
    ai_path = ROOT / "docs" / "downloads" / "AI内容校验结果.json"
    page = json.loads(page_path.read_text(encoding="utf-8"))["results"]
    ai = json.loads(ai_path.read_text(encoding="utf-8"))["audit"]
    assert page["方案 A：耐用与防丢"]["total_score"] == 100.0
    assert page["方案 B：普通低价"]["total_score"] == 32.0
    assert ai["passed"] == ai["total"] == 9
    print("营销页面与 AI 内容校验通过")


if __name__ == "__main__":
    verify_pet()
    verify_extra("home_consumables_us", "disposable face towels", 3.85, "家居消耗品案例")
    verify_extra("pet_hygiene_us", "Pet wipes", 3.90, "宠物清洁与如厕案例")
    verify_extra("pet_care_us", "Dog slow feeder", 4.10, "宠物洗护与慢食案例")
    verify_files()
    verify_marketing_outputs()
