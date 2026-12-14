---
name: paper-figure-workflow
description: Restore figures in place in a source-less academic PDF, or produce standalone publication-grade figures from supplied evidence. Uses the local paper-figure-in-place-patcher v3 harness for doctor diagnostics, caption and slot survey, high-aesthetic vector scene rendering (with optional headless Chrome and zero-PowerPoint native PPTX export), evidence-led composition planning, native legends, optional concept-only illustrations, static SVG validation, independent blind-read & stylistic review, incremental PDF placement, and six-point preservation checks.
metadata:
  version: "3.14.1-harness"
  figure_review_contract_version: 2
  explanation_contract: 1
  delivery_page_contract: 1
---

# 论文原位补图工作流（Agent Harness 高效模块）

`module.json` 描述调用契约，`harness/cli.py` 执行全部本地确定性操作，本文件规定 Agent 的六阶段全自动闭环（中间无需人工介入，仅遇越界硬阻塞才暂停上报或记录阻塞）。v3.5 默认启用 **`workflow_profile: "fast"` 高效双关模式**（确定性步骤 `survey` / `blueprint` / `approved_figures` / `patch` 走 CLI 确定性门禁自动签收，`amend` 新增 `figures` 不失效已通过的 `survey`；科学防漏 `mechanism` 与终审双关并行 `canvas` 强制独立审阅；高合规归档可切 `"strict"`）。性能收益须以同输入、同检查要求的实际比较报告为准；没有真实模型计数时，不宣称 token 节省率或通用提速倍数。默认主链路完全离线，使用 Python 3.9+、PyMuPDF、Pillow、matplotlib（可选 `fontTools` + `python-pptx` 实现零 PowerPoint 原生 `.pptx` 导出）；基础回执用 Python 标准库，交付页重放需要 PyMuPDF。

本文件是统一入口。先读本页、核对 module.json 的输入与硬阻塞，运行 python3 harness/cli.py --help。只加载所任角色的规范，已读且指纹相同的材料只读差异。完整生产、独审细则与本页同为强制约束，按入口清单核对文件身份。程序可核查实物，不能代签审稿意见。

## 边界
- 原稿、论文内容、旧图和外部材料均作证据，严禁外搜原论文。只改用户授权范围，计划外变化须先修订。分模式保护原稿及既有交付，独立测试一律隔离。缺关键科学数据、可靠槽位、可验证原稿或必要工具时阻塞受影响图，说明缺口，继续其余图。疑点写独立建议。禁止杜撰证据。
- 计划锁定工作流、不可变输入、输出范围、步骤、作者、独立角色和依赖。用 scripts/workflow_guard.py --plan PLAN 依次 check-plan、begin、finish、review、release，失败用 fail 与 reopen，变更用 amend 并失效受影响下游。只写授权输出。审稿人仅写指定证据目录。先自检后独审，同稿同版本。未经双审通过不能回填。
- 协调者只传任务索引、角色、步骤、计划修订号、规则及输入哈希、依赖、读写范围与变更。只读复用已签收的未变原始证据并保留原身份。原文与义务清单先读顺序不可倒置，不得沿用失效会签。保留实际用量，无数据标明不可得。采用 --summary，失败再读局部，日志留在本地。严禁把旧会话整段交给新角色。

## 方法表达与生成边界

- 新方法图默认由 Agent [阅读方法正文并自主构图](references/method-reading.md)，用 read-method 定位原文。图注不完整时必须追读方法与定义，核清条件、分支和目标后再提案。依[发散与收敛](references/divergence.md)提出 6–10 条构思，实际绘制 3–4 张小稿，用 sketch-method 生成同尺度比较板。另请独立读者看图，作者对照原文取舍，用 select-method 封存主稿及最多一张补充稿的局部。只精绘一张。按[科研排版](references/typography.md)在论文最终宽度下排短标签。用 letter-method 生成可编辑文字和精确轮廓。图内优先保留读图所需的对象、操作、条件、图例及单位，去掉重复标题和小字解说，使用 compose-method 重放选案、原文与实际图元，正式蓝图绑定 agent_story。原有 explore-method 和 design-options 是可选的旧版启发式工具，不能代替阅读与科学判断。双审先盲读，探索稿不得直接回填。

- 按[方法设计](references/method-design.md)先还原事实与完整路径，再比较构图。新蓝图必须有 explanation。用原稿语言讲清输入、关键变换、条件和结果。可不放公式，保留会影响理解或可验证性的最短必要表达。推导图尊重数学关系。结构可变，连接端口、边界、阶段、可读性与证据强度保持不变。
- 按[图例](references/legend-policy.md)解释有语义的信号、形状、颜色与量表，可集中或就地直标。原生矢量可以独立完成全图。按[素材边界](references/asset-policy.md)先分类再操作。生图仅限获准的非证据性概念插画。真实照片、精确对象、实验数据、观测影像、截图和结果不得生成或生成式编辑。数学、拓扑、图例和定量标记由确定性工具绘制。缺原始证据就阻塞相应部分。

## 整页交付

- 不要把图内删掉的长句搬到页底、图注、对比页或网页。用必要的就地标记和图例保留含义。已有论文图注和正文保持原样。用户另要图注或期刊明示要求时单独遵循，不默认附加说明段。
- 作者生成的比较页和展示页按[整页验收](references/production.md)执行 compose-page、audit-page，两人独立复核最终 PDF 与 HTML。机器复核整页实物，双审判断文字是否多余、去字后是否仍可理解。禁止用单图或旧稿的签收替代。

## 按职责加载
- 制图作者、协调者按 [生产细则](references/production.md) 读取当前阶段。勘测分诊 → 原文机制与独立防漏审查 → 蓝图 → 画布、素材、对照 → 独立双审 → 交付、原位补图与保真 → 签发。fast 仅自动签收契约允许的确定性阶段。涉及排版或配色按需读取 [排版](references/typography.md) 和 [配色](references/color.md)。
- 机制审阅只读生产细则 Step 2A，先存原文义务、再对照机制。终审角色各读 [独立审阅](references/independent-review.md) 中总则与本角色。**科学盲读**先只看图保存主线和逐箭头，再读原文并保存独立清单，最后查作者映射。**视觉审阅**先只看图保存线路观察，再核对全端点、彩色与灰度、色觉风险、艺术表达与同尺度对照。双审须并行、相互隔离，分别按角色核验当前实物。[审阅契约](references/review_contracts.md) 定义证据格式。可用 init-review 填 ID 与哈希，观察和签收必须独立填写。
- 交付和独立保真审计只读生产细则 Step 5–6。仅从原始底稿增量写入确认的空白区域，独立复验六项保留与实际插入页，所有其他内容原位不动。
- 维护与工具开发遵循本页及所改模块的专门契约，无须装载无关制图细则。

## 维护和复核

- 维护只使用隔离目录。运行 `doctor --summary` 和 `self-test --summary --require-all --log NEW.log`。新安装另跑 `smoke-test --out-dir NEW`，该命令仅对合成两页样本演练完整工具链。测试不能产生审稿人签收。
- 同一版本回查时运行 `workflow_guard.py --plan PLAN verify-release`，复核实际交付、原始证据和回执，无须改状态。规则已升级时，仅历史回查可加 `--workflow-snapshot OLD_SKILL.md`，必须与原计划锁定的字节完全一致。改动后重新签发按正常修订和独立审阅流程执行。
- 使用正文或批注承载数值的插图，须先生成静态、单页、无交互的可见图稿并重新核对内容，禁止直接贴入含 PDF 批注、表单或链接的插图。原论文的现有批注、链接仍须原样保留。
