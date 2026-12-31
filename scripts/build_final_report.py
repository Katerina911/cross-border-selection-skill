#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成《智能贸易》项目二期末报告。运行前请安装 python-docx。"""

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "智能贸易项目二_期末报告.docx"

GREEN = "315F50"
GREEN_DARK = "1F493C"
PALE = "EEF3EF"
PALE_WARM = "F6F1E8"
INK = RGBColor(24, 50, 43)
MUTED = RGBColor(91, 109, 102)
WHITE = RGBColor(255, 255, 255)


def set_run_font(run, size=10, bold=False, color=INK, east_asia="Microsoft YaHei"):
    run.font.name = "Arial"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east_asia)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color) if isinstance(color, str) else color


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=60, start=80, bottom=60, end=80):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table, color="D5DDD7"):
    for row in table.rows:
        for cell in row.cells:
            tc_pr = cell._tc.get_or_add_tcPr()
            borders = tc_pr.first_child_found_in("w:tcBorders")
            if borders is None:
                borders = OxmlElement("w:tcBorders")
                tc_pr.append(borders)
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                tag = f"w:{edge}"
                element = borders.find(qn(tag))
                if element is None:
                    element = OxmlElement(tag)
                    borders.append(element)
                element.set(qn("w:val"), "single")
                element.set(qn("w:sz"), "4")
                element.set(qn("w:space"), "0")
                element.set(qn("w:color"), color)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("智能贸易项目二  |  第 ")
    set_run_font(run, 8, color=MUTED)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    paragraph._p.append(field)
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, 8, color=MUTED)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8 if level == 1 else 5)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, 14 if level == 1 else 11, True, INK)
    return p


def add_body(doc, text, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.25
    if bold_prefix and text.startswith(bold_prefix):
        first = p.add_run(bold_prefix)
        set_run_font(first, 10, True)
        rest = p.add_run(text[len(bold_prefix):])
        set_run_font(rest, 10)
    else:
        run = p.add_run(text)
        set_run_font(run, 10)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    run = p.add_run(text)
    set_run_font(run, 9.5)
    return p


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    set_run_font(run, 8.5, True, MUTED)


def add_source(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run(f"数据来源：{text}")
    set_run_font(run, 7.5, color=MUTED)


def add_table(doc, headers, rows, widths=None, small=False):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, GREEN)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        set_run_font(run, 7.5 if small else 8, True, WHITE)
    header_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    header_pr.append(tbl_header)
    for row_idx, values in enumerate(rows):
        row = table.add_row()
        cant_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(cant_split)
        cells = row.cells
        for col_idx, value in enumerate(values):
            cell = cells[col_idx]
            set_cell_margins(cell)
            if row_idx % 2 == 1:
                set_cell_shading(cell, PALE)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if col_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(value))
            set_run_font(run, 7.2 if small else 8, col_idx == 0)
    if widths:
        for row in table.rows:
            for idx, width in enumerate(widths):
                row.cells[idx].width = Cm(width)
    for row in table.rows[:-1]:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True
    return table


def add_compact_heading_table(doc, headers, rows, widths=None):
    add_table(doc, headers, rows, widths=widths, small=True)


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(10)
    normal.font.color.rgb = INK
    normal.paragraph_format.space_after = Pt(4)


def build():
    doc = Document()
    configure_styles(doc)

    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.7)
    section.bottom_margin = Cm(1.55)
    section.left_margin = Cm(1.85)
    section.right_margin = Cm(1.85)
    section.different_first_page_header_footer = True
    add_page_number(section.footer.paragraphs[0])

    # 封面
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(80)
    p.paragraph_format.space_after = Pt(18)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("《智能贸易》课程项目二")
    set_run_font(run, 11, True, MUTED)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run("跨境电商平台数据挖掘与营销方案")
    set_run_font(run, 24, True, GREEN_DARK)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(42)
    run = p.add_run("——以亚马逊美国站猫项圈为例")
    set_run_font(run, 15, False, INK)

    cover_rows = [
        ("项目对象", "国内个人跨境电商小卖家的美国站选品与营销方案"),
        ("研究对象", "亚马逊美国站猫项圈"),
        ("团队成员", "曹逸、陈欣"),
        ("交付内容", "期末报告、答辩 PPT、可运行程序、展示网页与过程材料"),
        ("提交日期", "2026 年 12 月"),
    ]
    table = doc.add_table(rows=len(cover_rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table, "DDE3DE")
    for i, (label, value) in enumerate(cover_rows):
        set_cell_margins(table.cell(i, 0), top=90, bottom=90)
        set_cell_margins(table.cell(i, 1), top=90, bottom=90)
        set_cell_shading(table.cell(i, 0), PALE_WARM)
        table.cell(i, 0).width = Cm(3.2)
        table.cell(i, 1).width = Cm(11.0)
        p0 = table.cell(i, 0).paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r0 = p0.add_run(label)
        set_run_font(r0, 9, True, GREEN_DARK)
        p1 = table.cell(i, 1).paragraphs[0]
        r1 = p1.add_run(value)
        set_run_font(r1, 9)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(36)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("数据与代码仓库：https://github.com/Katerina911/cross-border-selection-skill")
    set_run_font(run, 8.5, color=MUTED)

    doc.add_page_break()

    # 执行摘要
    add_heading(doc, "执行摘要")
    add_body(doc, "本项目面向无自有品牌、预算有限、目标月销 100 件的国内个人小卖家，选择亚马逊美国站猫项圈作为分析对象。项目完成了四项任务：用数据筛选品类，调查主流营销方式，设计一套更适合小卖家的营销方案，并给出可执行的验证方法。")
    add_body(doc, "选品采用七层筛选：先按认证、带电、大件、季节性和风险排除不合适的商品，再进行官网核对、数据清洗、容量与净毛利测算、六维评分和稳定性检验。最终猫项圈加权得分 4.30，排名第一；切入价 15.49 美元，净毛利率 25.8%。")
    add_body(doc, "营销尽调发现，头部商品的共同短板集中在耐用性。现有卖家主要靠低价、普通卖点和广告争取位置，较少把“结构耐用”做成可验证的页面证据。新方案围绕这点展开：先完善 A+ 页面，再用宠物垂类微达人展示实测，最后只放大已经得到验证的内容。")
    add_body(doc, "按答辩意见，选品流程已整理为可重复运行的工具。用户只需提供商品数据和卖家参数，网页与命令行两个入口即可输出清洗结果、评分排名和验证结果。除宠物案例外，仓库还加入家居消耗品案例，用 40 条数据完成换品类运行，结果为一次性洁面巾第一、洗衣机清洁块第二。")
    add_body(doc, "项目当前的主要局限有四条：商品快照会变化，必须保留官网核对；35 条付费评论只适合验证文本分析流程，不能代表项圈整体口碑；项目没有真实投放账号，验证部分采用历史案例、模拟对照和专家盲评；物流与供应链打分仍由使用者提供，工具负责执行计算并保存依据。", bold_prefix="项目当前的主要局限")

    # 1
    add_heading(doc, "1  项目背景与研究对象")
    add_body(doc, "课程项目二要求用程序化方法解决三类问题：识别有出口潜力的产品，解释现有营销方式的效果，提出并验证更有效的方案。本团队把业务对象限定为国内个人小卖家：没有研发能力，从 1688 等渠道采购成品，现金预算有限，主要依靠公开页面和低门槛内容进入 Amazon 美国站。")
    add_body(doc, "平台选择 Amazon 美国站，原因是商品页、评论、榜单和价格信息可以获得，便于逐项核对；同时，A+ 页面、广告和达人合作都提供了相对成熟的公开案例。猫项圈被界定为高频更换的轻小件宠物用品，便于把研究重点放在完整流程和工具复用上。")
    add_heading(doc, "1.1  团队分工与过程记录", 2)
    add_body(doc, "团队按业务与数据两条线分工。业务线负责问题界定、类目排除、营销尽调、方案设计和报告表达；数据线负责数据获取、商品页核对、清洗评分、图表和程序实现。涉及权重、售价、采购价和渠道取舍的决定，由两人共同确认后写入配置或过程文档。")
    add_body(doc, "过程材料保留在 Git 仓库中。每次补采、修正、否决和程序调整均有对应提交记录；无法复核的链接、报价和数据不进入最终分析。报告中的关键数字均能回到原始 CSV、留痕表或程序输出。")

    # 2
    add_heading(doc, "2  数据挖掘与选品")
    add_heading(doc, "2.1  筛选流程", 2)
    add_caption(doc, "表 1  选品筛选链")
    add_compact_heading_table(
        doc,
        ["阶段", "处理方式", "结果"],
        [
            ["1  类目初筛", "对猫、狗用品类目逐项检查认证、带电、大件、耐用、侵权和季节性", "35 个子类目保留 8 个"],
            ["2  数据采集", "授权数据服务商导出，按类目头部 20 条采样，重点类目补到第 60 条", "320 条记录"],
            ["3  官网核对", "逐条打开商品页核对在售、价格和评论信息，无法复核的记录不入池", "89 条实测池"],
            ["4  数据清洗", "剔除电子件、大件和同款变体，每条记录保留剔除原因", "89 → 66 条"],
            ["5  容量与毛利", "计算月销容量、75 分位切入价、净毛利率和评论竞争", "8 → 4 个候选类目"],
            ["6  六维评分", "需求、竞争、毛利、差异化、物流、供应链加权评分", "猫项圈 4.30 分第一"],
            ["7  稳定性检验", "权重扰动 2,000 次，并对样本有放回重抽 2,000 次", "第一名保持稳定"],
        ],
        widths=[2.6, 10.6, 3.8],
    )
    add_source(doc, "本项目数据池与核对台账 [7]；授权数据快照日期为 2026-12-05，官网核对日期为 2026-12-05 至 2026-12-06 [6][7]。")

    add_heading(doc, "2.2  评分规则", 2)
    add_body(doc, "六维权重分别为需求规模 15%、竞争强度 25%、毛利空间 25%、差异化空间 20%、物流合规 10%、供应链可控 5%。竞争强度同时查看评论数量与头部销售占比，并按较严格的结果计算；任一维度低于 2 分直接淘汰，避免平均分掩盖明显短板。")
    add_body(doc, "净毛利按“售价减采购价、38% 综合费用与 FBA 配送费”计算。采购价优先使用 1688 实价；没有实价时按售价的 25% 估算。猫项圈采用实价 1.10 美元，切入价为 15.49 美元，净毛利率为 25.8%。")
    add_caption(doc, "表 2  通过硬算的类目评分")
    add_table(
        doc,
        ["类目", "需求", "竞争", "毛利", "差异化", "物流", "供应链", "加权分", "TOPSIS"],
        [
            ["猫项圈", "4", "4", "5", "4", "5", "3", "4.30", "0.841"],
            ["猫喂食", "3", "4", "4", "4", "5", "3", "3.90", "0.688"],
            ["狗项圈", "3", "3", "3", "5", "5", "3", "3.60", "0.467"],
            ["狗喂食", "4", "2", "2", "3", "5", "3", "2.85", "0.135"],
        ],
        widths=[2.2, 1.3, 1.3, 1.3, 1.5, 1.3, 1.5, 1.7, 1.6],
    )
    add_source(doc, "项目终评分数据与 data/pet_pool_89.csv；工具运行结果保存在 examples/pet_supplies_us/output/，计算程序来源见课程程序库 [8]。")

    # 3
    add_heading(doc, "3  主流营销方案尽调")
    add_body(doc, "尽调从市场、评论和营销手段三条线展开。市场线判断类目是否有新卖家进入空间；评论线找出买家反复抱怨的问题；手段线比较不同渠道的证据、成本和小卖家适配度。")
    add_heading(doc, "3.1  市场与竞争", 2)
    add_body(doc, "猫项圈畅销榜前 13 名商品来自 8 个卖家，产品形态包括 AirTag 定位项圈、刻字身份牌、反光安全扣项圈和多件装。价格从约 8 美元覆盖到 19 美元，价位没有集中在单一点上。大词前三个商品的点击合计约占 11.9%，说明搜索流量没有被单一品牌完全占据 [6]。")
    add_heading(doc, "3.2  买家痛点", 2)
    add_body(doc, "三家头部商品页的官方评论摘要中，耐用性问题分别出现约 799、250、421 次，是三者共同度最高的负面主题。买家主要抱怨固定套松脱、连接处断裂和使用一段时间后失去弹性。与此同时，头部页面更常强调反光、可调节、安全扣和 AirTag 兼容，耐用性没有被写成清晰的主卖点。")
    add_body(doc, "项目另用 35 条付费评论跑通星级分桶、关键词、主题、方面级情感和虚假评论检查。由于这 35 条实际来自胸背带，市场结论只引用项圈自身的官方评论摘要；这段数据用于证明文本分析流程可以运行，不作为猫项圈的样本结论。", bold_prefix="项目另用 35 条付费评论")
    add_caption(doc, "表 3  主流营销手段比较")
    add_table(
        doc,
        ["手段", "已有证据", "对小卖家适用性", "结论"],
        [
            ["A+ 页面", "Amazon 官方页面说明，基础 A+ 与高级 A+ 的案例销售额提升分别约 8% 和 20%", "不增加广告点击成本，内容可先做", "优先"],
            ["垂类微达人", "宠物垂类互动率约 5.0%，泛类约 2.4%；项目台账记录行业 ROAS 中位 7.40 美元", "单次投入小，便于按素材效果筛选", "第二阶段"],
            ["全漏斗广告", "Wuffes 案例记录收入增长 164%、ROAS 2.9", "需要持续预算，素材未验证前容易放大亏损", "后置"],
            ["直播", "未找到适合 10—15 美元猫项圈的可靠公开案例", "坑位费与退货成本对小卖家偏高", "暂不采用"],
            ["私域", "现有引用的复购数据缺少可复核来源", "猫项圈复购周期长，维护成本不低", "暂不采用"],
        ],
        widths=[2.3, 7.2, 4.7, 2.2],
        small=True,
    )
    add_source(doc, "项目《营销尽调报告 v2》S1—S10 台账 [6][7][9]；完整报告与来源台账已随仓库提交，查询日期 2026-12-06。")

    # 4
    add_heading(doc, "4  新营销方案与 AI 承担的工作")
    add_heading(doc, "4.1  方案目标与指标", 2)
    add_body(doc, "方案目标是用较低成本验证“耐用 + 防丢”能否成为购买理由。售价放在 10—15 美元中段，避免与 8 美元低价款只拼成本，也不直接进入 19 美元以上高价款。项目已实际完成第一阶段的概念页面样机和规则化内容审计；真实开店、达人合作与广告投放尚未执行。指标分为过程、验证和上线三层：过程看测试记录与页面模块是否完整，验证看盲评和对照，上线后看转化率、退货率、客诉率与广告投入产出。")
    add_caption(doc, "表 4  三阶段方案安排")
    add_table(
        doc,
        ["阶段", "主要动作", "完成标准", "停止或调整条件"],
        [
            ["A+ 页面", "增加织带拉力、扣具循环、AirTag 固定槽和防丢场景；统一主图、五点与 FAQ 的卖点顺序", "页面列出可复现的测试方法；数字和认证均由人工核对", "测试无法复现或数据与实物不符时不上线"],
            ["微达人", "选择宠物垂类 1—10 万粉账号；提供样品和统一测试脚本；按视频发布与成交佣金结算", "形成 3—5 条可复用实测视频；比较完播、点击和成交", "连续多批素材无点击时暂停，不扩大样品数量"],
            ["广告", "只投放页面和达人阶段表现较好的标题、主图与视频片段", "每组保留唯一变量，按周比较转化与投入产出", "ROI 连续 3 天低于 0.8 时停投并检查素材或承接页"],
        ],
        widths=[2.0, 7.6, 4.6, 4.0],
        small=True,
    )
    add_source(doc, "项目《新营销策略》与课程模块五第三章方法 [3][4][5]；项目未实际开店，表中的标准用于上线前预登记。")

    add_heading(doc, "4.2  AI 承担的工作", 2)
    add_body(doc, "AI 主要承担资料整理、代码辅助、文案初稿、评论归类和达人候选排序。商品参数、认证、价格、阈值、权重、渠道取舍和最终发布均由团队确认。AI 生成的内容必须回查商品资料、平台规则和数据来源，不能补充未提供的事实。")
    add_caption(doc, "表 5  AI 参与位置与人工复核")
    add_table(
        doc,
        ["工作", "使用的课程程序或方法", "项目状态与产出", "人工复核"],
        [
            ["评论整理", "rev_text_analysis.py、rev_absa_fake.py", "运行过流程演示；35 条评论来自胸背带，不进入项圈市场结论", "检查样本对象，避免跨品类套用"],
            ["选品评分", "sel_scorecard.py 与自建流水线", "实际运行；加权分、TOPSIS 和稳定性结果已保存", "团队设定画像、权重、底线和人工评分"],
            ["页面文案", "AI 辅助工具与三层校验", "已生成两套概念页面文案，含标题、五点、增强详情页与 FAQ；9 项规则检查通过，未正式上架", "明确 AirTag 不包含；未测性能数据保持待补"],
            ["达人筛选", "soc_kol_maxcover.py", "方法设计；未联系达人、未实际投放", "如后续使用，需复核账号质量与报价"],
            ["预算分组", "soc_uplift.py", "方法设计；未实际发券或投放", "不把候选方案当作真实收益"],
        ],
        widths=[2.1, 4.9, 5.0, 6.2],
        small=True,
    )
    add_source(doc, "课程程序库 [8] 与仓库 reports/AI使用说明.md、docs/Prompt记录.md。")
    add_body(doc, "项目实际制作了“耐用 + 防丢”和“普通低价”两套可打开的页面样机。完整页包含品牌页头、4 张概念图、价格与颜色、购买入口、夜间场景、AirTag 固定仓、安全释放扣、反光、身份标识、对照表、三步佩戴、设计规格和 FAQ；页面采用原创概念插画与本地交互，明确说明没有真实订单和实物测试数据。AI 辅助生成中文标题、五点、增强详情页和 FAQ，规则脚本检查禁用词、无依据性能数字、证据来源和 AirTag 使用边界，9 项检查全部通过。当前可测的 AI 赋能结果是 3 个标题、5 条五点、4 个详情页模块、4 个 FAQ 共 16 个内容单元，以及 9/9 项规则通过率；它不代表真实用户转化已经提高。规则化内容审计为完整页 100 分、普通低价页 32 分；该分数不是消费者 A/B 测试。历史案例中的评论和业务判断仍由团队确认。")

    # 5
    add_heading(doc, "5  策略有效性验证")
    add_body(doc, "本项目没有真实店铺和投放预算，因此不虚构转化结果。项目实际完成单案例历史回溯和两套页面样机的规则化内容审计；每组至少 30 人的页面模拟、专家盲评和真实店铺 A/B 完成设计但尚未执行。")
    add_caption(doc, "表 6  验证路径与实际状态")
    add_table(
        doc,
        ["路径", "要验证的问题", "执行方法", "判断标准"],
        [
            ["历史回溯", "差异化商品能否在新品阶段起量", "核对集成式 AirTag 项圈的上架时间、评论增长、价格和榜单位置", "已完成单案例核对；不是统计证明"],
            ["页面内容审计", "两种页面是否符合既定信息标准", "按痛点覆盖、证据密度、决策帮助、合规与真实性评分", "已完成：方案 A 100 分，方案 B 32 分；不是人群实验"],
            ["页面模拟对照", "两套页面是否更容易被理解和选择", "A 组耐用与防丢，B 组低价通用；每组至少 30 人", "已设计，尚未招募参与者"],
            ["专家盲评", "整套方案是否更具可执行性", "至少 3 名从业者按统一评分卡独立打分", "已设计，尚未邀请评审者"],
        ],
        widths=[2.2, 5.0, 6.0, 5.0],
        small=True,
    )
    add_source(doc, "课程模块五第四章“效果评估与全球电商合规” [5]；项目仓库 reports/04_策略有效性验证设计.md 与 reports/专家盲评实施包.md。")
    add_body(doc, "若后续上线，应在投放前登记指标：至少运行 2 个完整周，按访客随机分流；主指标为转化率，护栏指标为退货率、客诉率和广告投入产出。素材达到目标后再扩大预算，避免因短期 GMV 上升掩盖亏损。")

    # 6
    add_heading(doc, "6  标准化工具与跨品类演示")
    add_body(doc, "答辩后，项目把原流程整理成交付仓库。工具不把商业判断藏进代码，而是把卖家目标、费率、权重、阈值、类目排除和人工评分全部放入参数文件或 CSV。换品类时，使用者仍要采集并核对数据，但不需要修改算法。")
    add_caption(doc, "表 7  工具输入、计算与输出")
    add_table(
        doc,
        ["环节", "由使用者提供", "由程序完成", "输出文件"],
        [
            ["输入", "卖家画像、目标月销、权重、费率、人工评分、合规数据", "检查字段与数值是否完整", "参数配置、输入数据说明"],
            ["清洗", "电子、大件关键词；可用 final_keep 标记", "剔除记录、同款变体去重", "清洗日志与有效样本"],
            ["硬算", "采购价或估算比例、FBA 档费、目标份额", "容量、切入价、净毛利率与底线判断", "类目硬算表"],
            ["评分", "确认权重与人工维度", "六维评分、短板否决、加权与 TOPSIS", "评分矩阵与排名"],
            ["验证", "抽样次数、扰动幅度、随机种子", "权重扰动、bootstrap、翻转概率", "稳定性报告"],
        ],
        widths=[1.8, 7.0, 6.5, 4.0],
        small=True,
    )
    add_source(doc, "仓库 app.py、engine/、skill/run_pipeline.py 与 config/config.template.toml；课程程序来源见 [8]。")
    add_body(doc, "仓库提供三种使用入口：Streamlit 网页用于互动演示，命令行用于无界面复现，docs/index.html 静态网页可直接在浏览器打开。同一程序还跑通三组补充案例：家居消耗品一次性洁面巾 3.85 分第一，宠物清洁与如厕的宠物湿巾 3.90 分第一，宠物洗护与慢食的狗慢食碗 4.10 分第一。这些案例用于验证更换数据与参数后可运行，规模为 40—80 条，小于宠物主案例。", bold_prefix="仓库提供三种使用入口")
    add_body(doc, "运行方式见 README：安装依赖后执行 streamlit run app.py；或用 python skill/run_pipeline.py --config config.toml 复现实验。所有输入、输出、报告和网页均保存在同一仓库。")

    # 7
    add_heading(doc, "7  合规、风险、结论与局限")
    add_bullet(doc, "数据来源：授权数据服务商、Amazon 官方页面和人工公开核对；项目不绕过反爬机制，不采集登录后才能看到的内容。")
    add_bullet(doc, "证据边界：35 条付费评论低于建议样本量，且原对象为胸背带，只用于流程演示；项圈痛点以官网评论摘要为准。")
    add_bullet(doc, "参数边界：物流与供应链采用人工评分，程序不能替代对体积、认证、代工和小批量供货的判断。")
    add_bullet(doc, "验证边界：学生项目没有店铺和预算，当前完成的是单案例历史回溯、页面内容审计和验证设计；人群模拟、专家盲评与上线后的真实转化尚未执行。")
    add_bullet(doc, "工具边界：三组补充案例为 40—80 条记录，用于证明换品类可运行，不足以直接支持大规模投资决策。")
    add_bullet(doc, "合规风险：页面不得虚构测试、认证或用户评价；AI 生成内容必须核对事实、禁用词和平台承诺规则。")
    add_heading(doc, "7.1  结论", 2)
    add_body(doc, "项目已经完成可复核的数据筛选、营销尽调、程序化流程、概念页面和验证设计。猫项圈是本轮数据与卖家画像下的案例结论；营销方案目前能被证明的是信息结构更完整、事实边界更清楚，尚不能声称真实消费者转化更高。最终提交保留这一边界，并把未执行的人群模拟、专家盲评和上线测试作为下一步，而不是伪装成已有结果。")

    # 8 references
    add_heading(doc, "8  主要资料来源")
    references = [
        "深圳大学《智能贸易》课程组：《智能贸易课程项目说明与评分规则》，2026 年 9 月。",
        "深圳大学《智能贸易》课程课件：模块三第一章《海外市场调研》，2026 年秋季学期。",
        "深圳大学《智能贸易》课程课件：模块五第二章《智能选品、评论分析与内容生产》，2026 年秋季学期。",
        "深圳大学《智能贸易》课程课件：模块五第三章《社媒营销、AIGC 内容与品牌出海》，2026 年秋季学期。",
        "深圳大学《智能贸易》课程课件：模块五第四章《效果评估与全球电商合规》，2026 年秋季学期。",
        "Amazon 美国站猫项圈商品页、畅销榜和公开搜索页，访问日期：2026-12-05、2026-12-06、2026-11-29。",
        "极鲸云授权商品数据导出，快照日期：2026-12-05；仅用于课程项目内部研究。",
        "课程程序库：sel_scorecard.py、rev_text_analysis.py、rev_absa_fake.py、content_generate.py、soc_kol_maxcover.py 等，按课程材料及原文件许可使用。",
        "Amazon Seller Central A+ Content 与营销案例页面，查询日期：2026-12-06。",
    ]
    for idx, item in enumerate(references, start=1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.45)
        p.paragraph_format.first_line_indent = Cm(-0.45)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(f"[{idx}]  {item}")
        set_run_font(run, 8.5)

    add_heading(doc, "附录  仓库交付清单")
    add_table(
        doc,
        ["目录或文件", "内容"],
        [
            ["README.md / SKILL.md", "项目说明、运行方法与标准流程"],
            ["app.py / engine/", "网页版程序与分析引擎"],
            ["skill/ / config/", "零依赖命令行、参数模板与配置文件"],
            ["data/ / examples/", "宠物主案例、家居消耗品演示、数据模板"],
            ["reports/01—04", "课程四项交付内容的过程文档"],
            ["docs/index.html", "无需安装的展示网页"],
            ["reports/AI使用说明.md / docs/Prompt记录.md", "AI 参与位置、人工修改与关键对话记录"],
            ["答辩 PPT 与期末报告", "答辩材料、Word 原稿和 PDF 终稿"],
        ],
        widths=[7.0, 10.0],
        small=True,
    )
    add_source(doc, "GitHub 仓库：https://github.com/Katerina911/cross-border-selection-skill。")

    # 文档属性
    doc.core_properties.title = "跨境电商平台数据挖掘与营销方案——以亚马逊美国站猫项圈为例"
    doc.core_properties.author = "曹逸、陈欣"
    doc.core_properties.subject = "《智能贸易》课程项目二期末报告"
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
