#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键入口：跨品类通用的选品七层漏斗流水线。

用法：
    python skill/run_pipeline.py --config examples/pet_supplies_us/config.toml

换一个大类：
    1) 复制 config/config.template.toml，改参数、填类目判定；
    2) 把核对后的数据池 CSV 放到同目录（字段规范见 README）；
    3) 用同一命令跑，报告与留痕自动生成。
"""

import argparse
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stages  # noqa: E402


def main():
    ap = argparse.ArgumentParser(
        description="跨境选品七层漏斗 · 标准化流水线（零第三方依赖，Python ≥ 3.11）")
    ap.add_argument("--config", required=True,
                    help="config.toml 路径；input_csv 等相对路径按 config 所在目录解析")
    args = ap.parse_args()

    cfg_path = Path(args.config).expanduser().resolve()
    if not cfg_path.exists():
        raise SystemExit(f"[配置] 找不到 {cfg_path}")
    cfg = tomllib.loads(cfg_path.read_text(encoding="utf-8"))

    base = cfg_path.parent
    input_path = (base / cfg.get("io", {}).get("input_csv", "input_pool.csv")).resolve()
    if not input_path.exists():
        raise SystemExit(f"[输入] 找不到数据池 {input_path}（字段规范见 README）")
    out_dir = base / cfg.get("report", {}).get("out_dir", "output")

    stages.run(cfg, input_path, out_dir)


if __name__ == "__main__":
    main()
