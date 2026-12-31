# 跨境选品决策台与营销分析项目

《智能贸易》课程项目二。项目以 Amazon 美国站宠物用品为主案例，完成类目筛选、官网核对、数据清洗、六维评分、稳定性检验和营销尽调，再把人工决策参数化，做成可以更换品类运行的工具。

![宠物用品案例工作台](assets/showcase-pet.png)

**在线工作台：** <https://katerina911.github.io/cross-border-selection-skill/>  
**项目报告：** [智能贸易项目二_期末报告.pdf](智能贸易项目二_期末报告.pdf)  
**原始答辩 PPT：** [presentation/项目二_答辩PPT_原始版.pptx](presentation/项目二_答辩PPT_原始版.pptx)  
**离线展示包：** [项目展示页离线包.zip](docs/downloads/项目展示页离线包.zip)

## 项目结果

| 指标 | 结果 |
| --- | --- |
| 类目筛选 | 35 个子类目筛到 8 个候选，最终锁定猫项圈 |
| 数据核对 | 320 条采样，89 条实测池，清洗后保留 66 条 |
| 综合评分 | 4.30，排名第一；TOPSIS（逼近理想解排序法）0.841 |
| 商业假设 | 切入价 15.49 美元，估算净毛利率 25.8% |
| 稳定性 | 权重扰动首位翻转 0%；重复抽样保持第一概率 81.2% |
| 工具复用 | 同一程序跑通 4 个案例：宠物用品、家居消耗品、宠物清洁与如厕、宠物洗护与慢食 |

## 核心流程

1. 明确卖家画像：无自有品牌、预算有限、目标月销 100 件。
2. 从 35 个宠物子类目中按认证、带电、大件、季节性和风险规则初筛到 8 个候选。
3. 使用授权数据采样并回到 Amazon 官网逐条核对，形成 89 条实测池。
4. 清洗电子、大件和变体，保留 66 条有效样本。
5. 计算市场容量和净毛利，再用需求、竞争、毛利、差异化、物流、供应链六维评分。
6. 使用短板否决、TOPSIS、权重扰动和重复抽样（bootstrap）检查排名稳定性。
7. 通过竞品和评论尽调识别耐用性共同痛点，提出三阶段营销方案与验证设计。
8. 将权重、费用、阈值、类目规则和人工评分参数化，封装为网页版和命令行工具。

## 工具构成

- 网页版：`app.py`、`engine/`
- 零依赖命令行：`skill/run_pipeline.py`、`skill/stages.py`
- 参数模板：`config/config.template.toml`
- 数据模板：`data/data_template.csv`
- 交互工作台：`docs/index.html`、`docs/app.js`、`docs/styles.css`
- 课程程序副本：`vendor/`、`skill/lib/`

工具不自动抓取平台数据。使用者需要提供经过核对的数据、卖家目标、费用、权重和人工评分。

## 案例

| 案例 | 数据 | 第一名 | 备注 |
| --- | --- | --- | --- |
| 宠物用品 | 89 条 | 猫项圈，4.30 | 主案例 |
| 家居消耗品 | 40 条 | 一次性洁面巾，3.85 | 非宠物案例 |
| 宠物清洁与如厕 | 80 条 | Pet wipes，3.90 | 清洁、如厕消耗品 |
| 宠物洗护与慢食 | 80 条 | Dog slow feeder，4.10 | 2 条电子款被清洗 |

补充案例用于验证更换数据与参数后无需修改算法，不作为新的最终投资结论。

## 营销页面样机与内容审计

项目已经把“耐用 + 防丢”方案制作成两套可打开的页面样机：

| 页面 | 侧重点 | 规则审计得分 |
| --- | --- | ---: |
| [方案 A](docs/marketing/listing-a.html) | 完整商品页：4 张概念图、购买区、夜间场景、结构说明、对照、佩戴、规格和 FAQ | 100 / 100 |
| [方案 B](docs/marketing/listing-b.html) | 普通低价页：多色、可调节、铃铛和基础功能 | 32 / 100 |

该得分来自规则化内容审计，不是消费者 A/B 测试。详见：

- [页面样机与规则审计结果](reports/05_页面样机与内容审计结果.md)
- [AI 辅助内容与校验结果](reports/06_AI辅助内容与校验结果.md)
- [页面样机入口](docs/marketing/index.html)

AI 辅助生成 3 个中文标题、5 条五点描述、4 个增强详情页模块和 4 个常见问题；9 项事实、合规与边界检查全部通过。所有待实物测试的数据均保持为待补状态，没有编造性能数字。页面使用原创概念插画和交互，不代表已有真实实物照片、真实评论或真实订单。

## 报告与过程文档

| 内容 | 文件 |
| --- | --- |
| 期末报告 | [智能贸易项目二_期末报告.pdf](智能贸易项目二_期末报告.pdf) |
| 原始答辩 PPT | [presentation/项目二_答辩PPT_原始版.pptx](presentation/项目二_答辩PPT_原始版.pptx) |
| 选品方法摘要 | [reports/01_数据挖掘与选品摘要.md](reports/01_数据挖掘与选品摘要.md) |
| 营销尽调 | [reports/02_营销尽调摘要.md](reports/02_营销尽调摘要.md) |
| 营销尽调完整报告与来源台账 | [reports/营销尽调报告_v2_完整版.pdf](reports/营销尽调报告_v2_完整版.pdf) |
| 新营销方案与 AI 使用 | [reports/03_新营销策略与AI使用.md](reports/03_新营销策略与AI使用.md) |
| 验证设计 | [reports/04_策略有效性验证设计.md](reports/04_策略有效性验证设计.md) |
| 专家盲评实施包 | [reports/专家盲评实施包.md](reports/专家盲评实施包.md) |
| 页面样机与审计 | [reports/05_页面样机与内容审计结果.md](reports/05_页面样机与内容审计结果.md) |
| AI 内容与校验 | [reports/06_AI辅助内容与校验结果.md](reports/06_AI辅助内容与校验结果.md) |
| 数据来源与授权说明 | [reports/07_数据来源与授权说明.md](reports/07_数据来源与授权说明.md) |
| 项目过程时间线 | [reports/08_项目过程时间线.md](reports/08_项目过程时间线.md) |
| 素材与知识产权说明 | [reports/09_素材与知识产权说明.md](reports/09_素材与知识产权说明.md) |
| 方法说明 | [docs/方法说明-七层漏斗.md](docs/方法说明-七层漏斗.md) |
| 人工步骤检查单 | [docs/SOP-人工步骤检查单.md](docs/SOP-人工步骤检查单.md) |
| AI 参与说明 | [reports/AI使用说明.md](reports/AI使用说明.md) |
| 关键 Prompt 与团队判断 | [docs/Prompt记录.md](docs/Prompt记录.md) |

## 仓库结构与中文说明

代码目录和文件名保留常见的工程名称，方便直接运行；下面用中文说明每个位置的作用。

| 位置 | 中文说明 |
| --- | --- |
| `智能贸易项目二_期末报告.pdf` | 项目终稿报告，共 7 页 |
| `智能贸易项目二_期末报告.docx` | 报告可编辑原稿 |
| `presentation/项目二_答辩PPT_原始版.pptx` | 团队已经完成的原始答辩 PPT |
| `README.md` | 项目入口总说明 |
| `SKILL.md` | 可复用的标准选品流程 |
| `app.py` | Streamlit 网页版入口 |
| `engine/` | 网页版计算引擎 |
| `skill/` | 零依赖命令行流程和课程程序副本 |
| `config/` | 参数模板与配置说明 |
| `data/` | 宠物主案例数据、数据模板 |
| `examples/` | 四个可运行案例 |
| `examples/pet_supplies_us/` | 宠物用品主案例 |
| `examples/home_consumables_us/` | 家居消耗品补充案例 |
| `examples/pet_hygiene_us/` | 宠物清洁与如厕案例 |
| `examples/pet_care_us/` | 宠物洗护与慢食案例 |
| `reports/` | 四项课程交付文档与 AI 使用说明 |
| `docs/index.html` | 在线选品工作台页面 |
| `docs/app.js` | 工作台交互、切换案例和计算逻辑 |
| `docs/styles.css` | 页面样式 |
| `docs/data/cases.js` | 四个案例的前端数据 |
| `docs/marketing/` | 页面样机、A/B 对比和审计结果入口 |
| `docs/Prompt记录.md` | 规范化 Prompt、团队判断、否决与迭代记录 |
| `docs/方法说明-七层漏斗.md` | 七层筛选方法的详细解释 |
| `docs/SOP-人工步骤检查单.md` | 必须由人完成的检查和记录步骤 |
| `assets/` | README 中使用的作品页面截图 |
| `scripts/` | 报告生成和项目自动检查脚本 |

项目输入数据中的字段名属于通用 CSV 规范，例如 `category`、`price_usd`、`review_num` 等，因此保留英文原名；对应中文含义见下方“输入数据”一节。

## 运行网页版

环境：Python 3.11 或更高。

```bash
pip install -r requirements.txt
streamlit run app.py
```

静态工作台可以直接打开 `docs/index.html`，不需要安装环境。

## 运行命令行版

```bash
python skill/run_pipeline.py --config examples/pet_supplies_us/config.toml
python skill/run_pipeline.py --config examples/home_consumables_us/config.toml
python skill/run_pipeline.py --config examples/pet_hygiene_us/config.toml
python skill/run_pipeline.py --config examples/pet_care_us/config.toml
```

每个案例的输出保存在对应目录的 `output/`。

## 输入数据

通用 CSV 必填字段：

| 字段 | 含义 |
| --- | --- |
| `category` | 类目名称 |
| `price_usd` | 美元价格 |
| `month_sold_est` | 月销估测 |
| `review_num` | 评论数 |
| `month_sales_est_usd` | 月销售额估测 |

可选字段包括 `asin`、`title`、`rating`、`listed_date`、`leaf_name`、`logistics_score`、`supply_score`、`purchase_cost_usd` 和 `final_keep`。

## 数据与合规

- 主案例：授权数据服务商导出，快照日期 2026-12-05，并在 Amazon 美国站核对。
- 补充案例：Amazon 美国站公开搜索页快照，保存日期为 2026-11-28 至 2026-11-29。
- 不绕过平台反爬机制。
- 无法复核的链接、报价和数字不进入最终分析。

## AI 使用

AI 参与资料整理、代码辅助、数据处理、文本初稿和方法演示，并实际辅助生成了页面样机中的标题、五点、增强详情页模块和 FAQ。项目通过规则脚本检查禁用词、无依据性能数字、证据来源和 AirTag 使用边界，9 项检查全部通过。卖家目标、类目规则、权重、费用、采购价和最终业务判断不由 AI 自动决定。

选品工作台本身是明确的规则计算工具，不包含运行时大模型。AI 工具主要用于开发辅助、内容初稿和课程方法演示。

详见 [AI 使用说明](reports/AI使用说明.md) 和 [Prompt 记录](docs/Prompt记录.md)。

## 当前边界

- 35 条付费评论来自胸背带，只用于验证文本分析流程，不代表猫项圈整体口碑。
- 项目没有真实店铺和投放预算，验证部分为历史案例核对与验证设计。
- 补充案例为 40—80 条，只用于证明更换数据与参数后可运行。
- 物流与供应链评分仍需使用者按真实商品填写。
- 工具没有接入实时平台数据，也不替代供应商报价和合规确认。

## 自动检查

```bash
python scripts/verify_repo.py
```

检查主案例及三个补充案例的排名结果，并确认主要交付文件存在。
