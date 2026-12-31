#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成页面样机与规则审计结果 PDF。"""

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "downloads" / "页面样机与规则审计.pdf"
AUDIT = ROOT / "docs" / "downloads" / "页面内容审计结果.json"
AI_AUDIT = ROOT / "docs" / "downloads" / "AI内容校验结果.json"

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))


def build():
    page_audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    ai_audit = json.loads(AI_AUDIT.read_text(encoding="utf-8"))["audit"]

    doc = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="营销页面样机与规则审计结果",
        author="跨境电商选品决策项目",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "CNTitle", parent=styles["Title"], fontName="STSong-Light",
        fontSize=20, leading=27, textColor=colors.HexColor("#10243d"),
        alignment=TA_CENTER, spaceAfter=12,
    )
    subtitle = ParagraphStyle(
        "CNSubtitle", parent=styles["Normal"], fontName="STSong-Light",
        fontSize=10, leading=15, textColor=colors.HexColor("#64748b"),
        alignment=TA_CENTER, spaceAfter=18,
    )
    heading = ParagraphStyle(
        "CNHeading", parent=styles["Heading2"], fontName="STSong-Light",
        fontSize=14, leading=20, textColor=colors.HexColor("#10243d"),
        spaceBefore=12, spaceAfter=7,
    )
    body = ParagraphStyle(
        "CNBody", parent=styles["BodyText"], fontName="STSong-Light",
        fontSize=9.5, leading=15, textColor=colors.HexColor("#243247"),
        spaceAfter=7,
    )
    note = ParagraphStyle(
        "CNNote", parent=body, fontSize=8.2, leading=12,
        textColor=colors.HexColor("#64748b"), leftIndent=6,
    )

    story = [
        Paragraph("营销页面样机与规则审计结果", title),
        Paragraph("耐用与防丢方案 A / 普通低价方案 B · 概念样机，不是正式 Amazon 商品页", subtitle),
        Paragraph("一、实际完成的内容", heading),
        Paragraph(
            "项目已制作两套可打开的页面样机。方案 A 是完整商品详情页：包含品牌页头、4 张商品图、"
            "购买信息、夜间场景、AirTag 固定仓、安全释放扣、反光、身份标识、测试方法、对照表、"
            "佩戴步骤、设计规格和常见问题。方案 B 保留普通低价页写法，只介绍价格、颜色、可调与铃铛。"
            "规则脚本比较痛点覆盖、证据密度、决策帮助、合规与真实性。",
            body,
        ),
        Paragraph("二、规则化内容审计结果", heading),
    ]

    rows = [["页面", "痛点覆盖", "证据密度", "决策帮助", "合规真实性", "总分"]]
    short_names = {"方案 A：耐用与防丢": "方案 A", "方案 B：普通低价": "方案 B"}
    for name, result in page_audit["results"].items():
        rows.append([
            short_names.get(name, name),
            str(result["pain_score"]),
            str(result["evidence_score"]),
            str(result["decision_score"]),
            str(result["compliance_score"]),
            str(result["total_score"]),
        ])
    table = Table(rows, colWidths=[35 * mm, 24 * mm, 24 * mm, 24 * mm, 28 * mm, 22 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "STSong-Light"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#10243d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dbe3ec")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7fa")]),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(table)
    story.append(Spacer(1, 8))

    story.extend([
        Paragraph(
            "方案 A 覆盖耐用性与防丢两类需求、六类证据模块和五类决策帮助，未发现禁用词或无依据性能数字。"
            "方案 B 只覆盖部分耐用描述，缺少防丢场景、测试方法、对比和 FAQ，并存在一条没有证据的“耐用材料”宣称。",
            body,
        ),
        Paragraph("三、AI 辅助页面文案与校验", heading),
        Paragraph(
            "AI 辅助生成 3 个中文标题、5 条五点描述、4 个增强详情页模块和 4 个常见问题。"
            "内容中没有虚构拉力、循环次数、反光效果或安全扣触发数据；这些项目均标记为待实物测试。"
            f"规则校验共 {ai_audit['total']} 项，{ai_audit['passed']} 项通过。",
            body,
        ),
        Paragraph("四、结果的含义与边界", heading),
        Paragraph(
            "审计结果表明方案 A 更符合项目事先确定的信息和证据标准，不代表真实用户一定更喜欢或转化更高。"
            "每组至少 30 人的页面评价、专家盲评和真实店铺 A/B 尚未执行；广告 ROI、转化率、GPM 也没有实际结果。",
            body,
        ),
        Paragraph(
            "复核文件：docs/marketing/listing-a.html、listing-b.html、"
            "docs/downloads/页面内容审计结果.json、AI内容校验结果.json。",
            note,
        ),
    ])
    doc.build(story)
    print(OUTPUT)


if __name__ == "__main__":
    build()
