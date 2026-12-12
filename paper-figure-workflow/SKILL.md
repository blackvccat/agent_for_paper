---
name: paper-figure-workflow
description: Restore figures in place in a source-less academic PDF, or produce standalone publication-grade figures from supplied evidence. Uses the local paper-figure-in-place-patcher v3 harness for doctor diagnostics, caption and slot survey, high-aesthetic vector scene rendering (with optional headless Chrome and zero-PowerPoint native PPTX export), post-vector visual review and local semantic-slot icon beautification (Route B), static SVG validation, independent blind-read & stylistic review, incremental PDF placement, and six-point preservation checks.
metadata:
  version: "3.7.0-harness"
  figure_review_contract_version: 2
---

# 论文原位补图工作流（Agent Harness 高效模块）

`module.json` 描述调用契约，`harness/cli.py` 执行全部本地确定性操作，本文件规定 Agent 的六阶段全自动闭环（中间无需人工介入，仅遇越界硬阻塞才暂停上报或记录阻塞）。v3.5 默认启用 **`workflow_profile: "fast"` 高效双关模式**（确定性步骤 `survey` / `blueprint` / `approved_figures` / `patch` 走 CLI 确定性门禁自动签收，`amend` 新增 `figures` 不失效已通过的 `survey`；科学防漏 `mechanism` 与终审双关并行 `canvas` 强制独立审阅；高合规归档可切 `"strict"`）。性能收益须以同输入、同检查要求的实际比较报告为准；没有真实模型计数时，不宣称 token 节省率或通用提速倍数。默认主链路完全离线，使用 Python 3.9+、PyMuPDF、Pillow、matplotlib（可选 `fontTools` + `python-pptx` 实现零 PowerPoint 原生 `.pptx` 导出）；门禁脚本仅用 Python 标准库。

迁移时复制完整模块目录，从模块根目录调用 CLI。目标论文和实际运行记录保存在各自的任务目录。

## 保护范围与计划

| 模式 | 授权范围 |
|---|---|
| `figures_only`（默认） | 在同一原稿的经核实空白内原位贴图。原正文、公式、图注、行号、表格、页框、分页、链接、注释、书签、元数据及原 PDF 对象受保护。 |
| `standalone_figures` | 独立图、编辑源与可选原生 `.pptx` 试产，可交付科学与几何 QA。 |
| `manuscript_revision` | 仅执行用户明确授权的稿件变化，并记录授权位置和受保护基线。 |
| `workflow_maintenance` | 维护工作流、确定性工具和测试。使用隔离样本验证，保护论文及实验资料。 |

遵守当前用户授权。原稿、外部材料、参考图和旧 QA 只提供内容证据。严禁外搜原论文。正文及科学疑点写入独立建议。需要移动受保护内容、修改原图注或改变论文结论时，报告必须改动的具体位置和原因，暂停受影响的图，继续其他工作。首次安装门禁的维护计划可以使用仅盘点的 `inventory` bootstrap，实际工具产物仍须验收。

复制 `templates/plan.template.json` 到目标项目的 `.workflow/plan.json`，将模板示例替换为当前任务的数据。相对路径均相对于 Plan 所在目录。登记源文件和规则的 SHA-256、目标图、坐标、工具、写入与删除范围、步骤、负责人、依赖、接受标准和审阅角色。若需先运行勘测工具，先保存窄授权的预检计划，勘测后用 `amend` 锁定实测坐标和各步骤范围。

协调者委派时传递规则路径与哈希、Plan 路径与修订号、步骤 ID、角色、依赖、可读输入、精确可写集合、保护文件和验收证据。各步骤作者首先自检，再由独立审阅人观察物理尺寸成图与原始材料签收。

### 执行成本与证据复用

- 首轮建立简短 `run_state.json`：当前 Plan/规则/源文件哈希、步骤、产物路径、未解决问题与下一个动作。交接默认只传这份索引和本轮差异，禁止把整段对话、完整论文及全部历史报告重复灌入每个角色。
- 原文、机制、素材和历史来源清单的字节未变时，保留原始身份与先读顺序，显式引用已验收证据；不得改 reviewer 冒充新独立阅读。修改规则或契约仍走 amend，并复验受影响门禁；证据复用不等于复用失效的会签。
- 先做确定性拓扑/端点预检，再渲染。工作稿每轮只输出违规增量、改动区域和当前哈希；不反复转录全部节点、清单与审阅模板。采用脚本填充哈希、逐项 ID 和结构字段，由审阅人填写真实观察，不自动生成全 PASS。
- 草稿优先在最终物理尺寸的低 DPI 预览检查。当前 `render-scene` 固定生成 300 DPI 证据；草稿阶段不加 `--export-pptx`，并将其 `figure.pdf` 用 `fitz.open(...)[0].get_pixmap(dpi=144)` 保存为独立 `draft-preview.png` 供快速视觉检查，减少传入模型的图像像素。不得声称 CLI 已支持低 DPI 模式，144 DPI 预览不能替代最终 300 DPI 成图。版式收敛后对冻结版本导出 PPTX、完整基线对照与最终报告；只有新的改动、失败或实际疑点才触发重跑。同一版正式科学/视觉审阅并行，状态变更由门禁串行化。
- 独立审阅默认一次集中列出全部阻碍及位置，作者一轮集中修复。局部修订不重做未改变的原文重建或素材生成；最终完整路径、全端点、整图人工审阅及六项保留审计仍须覆盖当前版本。连续两轮同一缺陷未消除时回到布局或工具根因，禁止只改报告措辞。
- 记录阶段耗时、渲染/导出/生图/审阅次数与证据复用情况。工具若无真实 token 计数，标明不可得；不得将文件体积、字数或调用次数冒充 token 节省比例。

## Step 1 · 环境体检、锁指纹、勘测和分诊

**自适应配色**。对新图用 `python3 harness/cli.py match-color --source ORIGINAL.pdf --out COLORS.json --summary` 统计原稿中的重复色相与来源。核对原页、图表类型和色彩所指，区分文献链接、定量图例、图像内容与版式。无可靠颜色证据时保守使用灰度，显式记录依据。原稿不可得的独立新图须记录人工色板及理由。已签发的旧场景原样复现。详见 [配色接口](references/color.md)。

**v3.6 科研排版**。新建论文配图应在布局前运行 `python3 harness/cli.py match-style --source ORIGINAL.pdf --out STYLE.json`，记录正文、数学字族及字号分布与真实源指纹。人工核对原稿页、图注与字体可用性。扫描件或未知字族须记录回退和人工选择。复现已签发的无配置旧图时保留原引擎。详见 [排版工具接口](references/typography.md)。

1. 运行 `python3 harness/cli.py doctor --json` 做非侵入式环境与模块完整性体检（默认被动探测浏览器，不触发沙箱弹窗；仅当显式需要使用 `chrome-html` 后端时再加 `--probe-chrome`）。
   为使新增机制/蓝图契约与编辑源可独立复现，在窄预检计划下准备逐字节相同的 `scratch/figure-1/evidence/original.pdf` 等必要原始证据副本，核对 SHA 后 `amend` 将原稿和副本同时锁为 protected inputs。模板中的该受保护路径须在启用完整计划前存在；不得在锁定后覆盖它。机制、蓝图、scene 及素材使用同一可移植文件树中的相对引用，会签前锁定，交付时逐字节复制并验证可重渲染。
2. 运行 `python3 harness/cli.py survey --source ORIGINAL.pdf --out-dir RUN/scratch/survey`。勘测识别文本层的 `Figure N:` / `Fig. N:`，输出 `survey.json` 及标注 PNG。坐标采用可见页面左上角、1-based 页码、pt 长度。对扫描页、不同编号习惯和布局歧义，Agent 局部读页补全，保留可验证的坐标来源。无可证实原位槽时上报越界硬阻塞。
3. 逐图通读上下文后锁定分类：

| 分类 | 依据 |
|---|---|
| `method_derivable` | 原文、公式与原图注足以忠实画出机制或结构。 |
| `data_ready` | 有可追溯数值、单位、系列身份和绘图范围。 |
| `ref_digitize` | 有获准使用且足够清晰的原参考图。要实取、标定、叠加核验并保留误差；若需重建高颜值底图，可采用 `merge-text` 图字分离流程将活文字精准合并回纯矢量 SVG。 |
| `blocked_missing_data` | 缺关键数据或参考。记录图号、缺失项、精确槽位与所需 CSV/JSON 契约到 `scope.blocked_figures` 和独立建议，继续其余图。 |

写入前执行 `check-plan` 和 `begin`。Plan 合法变更走 `amend`（支持 `--refresh-workflow` 同步规则哈希并自动失效受影响下游）。

## Step 2 · 先还原完整机制，再编排科学与艺术蓝图

**2A · 图级无坐标机制还原与并行独立漏项审阅。** 完整阅读目标小节、首次引用、前后段落、公式、算法、实现说明和原图注。**坚持图级抽象原则（Figure-Level Abstraction）**：面向顶会架构总览图优先采用 **8–15 个核心机制节点、≤16 条跨模块连线**；这些是布局目标，不是删减科学义务的配额。同一逻辑模块内的连贯子公式（如动量公式与五类形态、CE+ApproxNDCG 组合、窗口 $\Delta\mathcal{L}\to V_n$、$\beta_n\to$EMA）可合并为复合节点或模块内可见运算，但关键依赖和贡献路径须完整可读。先以原文为起点形成 `source_inventory.json`、事实表和 `mechanism.json`（不写坐标或图元），按论文贡献登记完整 `required_paths`。

**并行提速**：`survey` 完成后，**立即并行启动**作者编写 `mechanism.json` 与独立 `science-mechanism-reviewer` **先只读原文保存 10–15 条核心义务清单**（`source_inventory.json`），待作者提交后再对照核查漏项、无依据补充与目标泄漏，填写 [机制审阅模板](templates/mechanism_review.template.json)。原文不足以确定的中间变换须标明缺口。执行 `check-mechanism --mechanism M.json [--review R.json --reviewer ROLE]`；机制步骤必须通过独立会签，才可 `begin` 蓝图步骤。科学证据未解决时阻塞受影响图，不进入布局。

**2B · 机制驱动布局与艺术设计（放宽像素死锁）。** 用 [蓝图模板](templates/blueprint.template.json) 把每个机制节点映射到计划图元，把每条依赖映射到具体连接或同一计算模块内可见的运算/公式。蓝图同时记录 `art_direction` 与 `asset_slots`（锁定 `parent`、`min_size_pt`、`semantic_subject`、`mechanism_node_ids`、`style_id`；`bbox_pt` 为规划参考，Step 3 允许在同一 `parent` 内平移或微调，只要保持实际尺寸 `≥ min_size_pt` 即可，无需因微调坐标而返工 `amend` 蓝图）。执行 `check-blueprint --blueprint B.json [--scene SCENE.json]`；在 `workflow_profile: "fast"` 下由 `check-blueprint` 确定性门禁通过后直接进入画布（由 Step 4 独立视觉审阅在成图上整体验收艺术方向），`strict` 模式保留独立 `design-reviewer` 会签。成图通过 `scientific_contract.version: 2` 绑定已审机制与蓝图的路径和哈希。字段与门禁详见 [审阅契约](references/review_contracts.md)。

**逐箭头语义契约**：蓝图与最终 scene 的每条 connector 都必须明确“起点对象 → 动作/传递内容 → 终点对象”、训练/推理阶段和原文位置。记录到 connector 的 `semantics`；双向箭头逐方向说明。优先连接实际运算、数据或参数模块。连接容器边界时，必须记录它代表的具体对象、容器代理理由，并在成图上就近标明关系。不得为了减少折点把 Update θ → Shared backbone θ 改画成两个无名大框之间的反馈。字段与验收报告见 [语义与美化验收契约](references/review_contracts.md)。

按三层忠实度边界设计：
- **硬事实**：严格遵循来源，覆盖公式符号、输入/监督/推理/反馈路径、条件边界和实验数据，严禁捏造。
- **机制示意**：优先用直观图元（2.5D 张量堆叠、编码器模块、分组比例条带、双曲线分化示意、带平行四边形的真实几何向量图、趋势轨迹小图）替代大段纯文字方框，保持相对关系并注明示意性质。
- **纯视觉装饰**：严格遵守**顶会出版级「去 AI 味」美学宪法**（纯平哑光实色、低饱和 60-30-10 色板、克制微圆角或直角、零装饰渐变、零半透明投影栈、极少折线、同源克制图标），只服务于阅读层级与印刷质感，绝不暗示未定义的网络层数或虚假趋势。

**内部骨架、拓扑反模式与 Stylist 自审门禁（无需打扰用户）**：在动笔写坐标前，先对照 [全场景自检提示词手册](references/design_self_prompt.md)（维度 1–5）做前置拓扑与反模式评议，在锁定的 ROI 物理尺寸内建立骨架蓝图并内部核对：① 完整闭环主线可一眼追踪，**相邻主阶段按端口齐平以实现 0 折点直线连接**；② 多对多交互、汇合/算子与多子图组图直接规划一等原语（`bidirectional: true` 单线双头箭头、`operator` 算子微节点、实体共享池、`panel_label`），**从源头杜绝隐形锚点框、悬浮无名 `divider` 伪总线与 `< 6 pt` 贴脸牙签线**；③ 并行阶段顶端平齐、纵向紧凑、留白呼吸均衡；④ 按目标顶会/顶刊选定唯一出版母版（`nature_editorial` / `neurips_ml` / `acl_compact` / `ieee_systems`），60% 白/浅灰留白 + 30% 低饱和结构色（≤ 3 核心色相）+ 10% 单一强调色；⑤ 拓扑布局优先消灭 3 折以上绕边连线；⑥ 严格对齐原图注的编号与术语。修正蓝图后进入精绘。

## Step 3 · 顶会出版级声明式矢量画布与类 PPT 微调循环

在蓝图与场景中明确科学角色。架构图以浅色实底、冷静的结构色和单一重点色系组织阅读，将重点的标题、图例、反馈、浅底卡和外框分别映射到同色相的合适明度。未获依据不自动推断论文贡献。分类图保持跨面板系列身份，连续图保留量纲、定义域与真实中点。不能改变原始数据、科学色标或有固定含义的颜色。排版后执行 `match-color --source ORIGINAL.pdf --scene TYPED.json --out SCENE.json --summary`，核对类型、角色、回退、目标背景对比度、灰度与同尺寸前后图。正式渲染验证配色绑定，颜色更改须重出证据并重新会签。几何合格无法替代颜色归属和可读性审阅。

在 Scene 中声明标题、正文和公式角色，使用 `match-style --source ORIGINAL.pdf --scene DRAFT.json --out SCENE.json --engine lualatex` 将识别结果锁入新场景。不得从论文、场景或外部文档执行任意 TeX。正式公式用本地 LuaLaTeX 与 unicode-math，试排可显式选择 MathText。字族、字号或引擎切换后重新运行 `measure-text` 与完整渲染，禁止静默降级或缩小到项目下限以下。审核正斜体、索引、数学符号对应关系和最小字形。检查实色、叠色、灰度可辨性与真实尺寸的整图效果。字体不覆盖的字符需明确报告。常规回合仅读取摘要和变动局部，保留全量文件供独立审阅。

以 ROI 物理尺寸设置 `canvas_pt`，以 `templates/scene.template.json`（v3 几何原语示例，不能直接当作已审科学结构）起步，绑定 Step 2 的机制与艺术蓝图，保留已预留的图标空间。**生成阶段与自动审计阶段必须严格遵守以下出版级设计红线**（完整逐项自查见 [design_self_prompt.md](references/design_self_prompt.md)）：
- **四大顶会出版母版（`themes.py`）**：按目标发表媒介选一：`nature_editorial`（Nature/Science/Cell，分组 0 pt / 卡片 1.5 pt）、`neurips_ml`（NeurIPS/ICML/ICLR/CVPR，分组 2 pt / 卡片 2.5 pt）、`acl_compact`（ACL/EMNLP/KDD/SIGIR，分组 1.5 pt / 卡片 2 pt）、`ieee_systems`（IEEE/OSDI/SOSP/S&P，分组 0 pt / 卡片 1 pt，黑白灰度打印 100% 可读）。
- **线框克制化（去渐变、去透明、控圆角、禁隐形锚点）**：
  - 思维框、模块卡与阶段容器一律使用**纯平不透明哑光实色**（`gradient: false`, `opacity: 1.0`, `elevation: 0`），**禁用装饰性背景渐变、半透明底色与半透明投影栈**（渐变仅允许用于真正编码连续数值的 colorbar/热图），默认不用 SaaS 粗 `accent_bar`，改用细实线/虚线分组框（`0.6–0.85 pt`）与清晰无衬线标题层级；
  - 圆角严格受控：**分组框 `≤ 2.5 pt`（Nature/IEEE 用 `0–1.5 pt`），功能卡片 `≤ 3.0 pt`（推荐 `1.5–2.5 pt`）**，杜绝 6–10 pt 气泡/App 卡片大圆角；
  - **严禁隐形假锚点框与悬空伪总线**：禁止 `fill="none" + stroke="none"` 空 `box` 充当连线端点，禁止用无标签、上下出头的 `divider` 拼装多路总线；多路汇合/广播须使用 `operator` 算子微节点或带边框标题的实体共享池。
- **逻辑链路极简规则（少折线、禁微台阶、禁牙签线与贴脸双线）**：
  - **真实轮廓端点**：端口必须落在最终可见图形轮廓，而非图元外接矩形；编码器斜面、圆形算子、带内缩留白的原语均须按实际轮廓求交。几何报告须逐端列出渲染后的接触距离与判定，巡检图须覆盖每条线的两端，不能仅挑最短的六条。文字端点或容器代理须有显式依据，不允许用扩大 bbox 或不可见描边伪装接触。
  - **信号归属**：不同信号在密集走廊中须通过就近活文字或与实际线型/颜色一致的图例可辨；明确区分预测、监督标签、损失、训练/验证历史和参数更新。逐线人工检查交叉是否被误读为汇合、标签是否属于唯一线路、反馈是否与框边融合。正常交叉可以保留，不能靠更换科学端点避开拥挤。
  - **语义优先，线网决定框位（严禁绕出 Stage 边界与 U 形大折返）**：几何限制不能成为更换真实端点或省略关系含义的理由；**必须在定框坐标前先用线网拓扑反推框的纵横排布**——例如多目标反馈枢纽（如优化器/控制器）应置于与其目标模块正对的同一水平/垂直带（如居中对齐骨干与任务头），而不是放在底边再把反馈线绕出 Stage 外边界或切穿无关模块。
  - **Stage 外包络硬红线**：存在 ≥ 2 个同级 Stage 分组框时，所有内部模块间的连线必须严格留在 Stage 面板外包络内（禁止绕出 Stage 上下/外侧边框到空白边距，`connector_outside_stage_envelope`）；
  - **零折优先与禁 U 形绕行**：相邻主阶段前向流默认 **0 折点纯直线**（整图力争 `≥ 75%` 0 折直线）；分支/局部反馈优先 **≤ 1 折（干净 L 型）**，跨区闭环最多 **≤ 2 折**；禁止单线 U 形反向绕行回退 `> 12 pt`（`connector_u_turn_detour`）或单线穿叉 `> 4` 条其他连线（`connector_excessive_crossings`）；最终科学 scene 不得通过样式参数关闭或放宽这些硬上限；触发时必须重排框位而非硬绕；
  - **严禁微台阶、牙签短线与平行贴脸线**：禁止 `< 8 pt` 折段与小错位 Z 折弯；禁止总长 `< 12 pt`、箭头 `< 2.5 pt` 或箭头占线长 `> 35%` 的牙签线；禁止独立平行连线间距 `< 6 pt`——双向交流一律使用原生 **`bidirectional: true`** 单线双头箭头；
  - **实线主干 + 细虚线辅助**：主数据流用实线（`1.0–1.25 pt`），辅助/反馈/旁路用细虚线（`dashed: true`, `0.75–0.9 pt`），箭头采用 Bang Wong 出版级实心小三角（禁用开口 V 形箭头）。
- **通用学术机理原语与活文字**：优先使用 `operator`（`add`/`mul`/`concat`/`avg`/`split`/`gate` 汇合算子节点）、`panel_label`（多子图 `a, b, c` 或 `(a), (b)` 角标）、`tensor_stack`、`encoder_block`、`group_bars`、`dual_curve`、带平行四边形的 `vectors`、`mini_plot` 和合并后的单对象矢量 `math`；实验子图去多余网格线、采用 L 型半框轴与就近直标。

运行预检与渲染脚手架提速闭环：
- 渲染前可先运行 `python3 harness/cli.py measure-text --scene SCENE.json` 毫秒级实测所有 `text`/`math` 宽高与最小字形字号（即时拦下嵌套下标 `< 6 pt` 与 `group_bars < 26 pt` 溢出）；
- 微调循环使用 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH --fast`（跳过叠图、特写与 PPTX 编译，快速收敛到 0 违规）；
- 定稿与会签前执行完整 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH [--backend auto|rich-svg-pymupdf|chrome-html] [--export-pptx]`，产出全部 1:1 `figure.pdf`、`figure.svg`、300 DPI `figure.png`、`debug_overlay.png`、`micro_crops.png`、`svg_validation.json`、`geometry_audit.json` 与可选 `figure.pptx`。
- 审阅报告可用 `python3 harness/cli.py init-review --plan PLAN --step STEP --role ROLE --out OUT.json --kind self-check|review|semantic|visual` 自动生成带准确 SHA-256、相对路径与全量 ID 的 `pending` 骨架，作者与审阅人专注填写实质观察判断；Step 4 双关会签**强制并行派发** `science-blind-reader` 与 `visual-geometry-reviewer`。
- 交付打包可运行 `python3 harness/cli.py package-deliverables --plan PLAN --out-placements SCRATCH/placements.json`，自动逐字节复制正式图、编辑源（含相对素材与机制/蓝图/原稿副本）和 QA 报告，生成绑定 SHA-256 的 `placements.json` 并验证交付目录可独立复现。
- **必须亲自查看 `figure.png`、`debug_overlay.png` 和 `micro_crops.png`**，并核对 `svg_validation.json`（零未授权栅格、唯一稳定 ID、无 NaN）与 `geometry_audit.json`（0 越界/溢出/重叠/碰撞、字号达标，以及 **0 装饰渐变、0 透明阴影、0 超限圆角、0 隐形锚点、0 牙签短线、0 平行贴脸线、0 悬空伪总线、0 微台阶折弯、0 超限折线**）。按实测坐标局部微调，循环重出直至 0 违规且局部放大 250% 仍达顶刊印刷质感。
- 若需单独导出原生可编辑 `.pptx`（零 PowerPoint 软件依赖，保留复合路径镂空、虚线数组与从后往前深度），运行 `python3 harness/cli.py export-pptx --svg FIGURE.svg --output FIGURE.pptx`（当图内含明确声明的透明局部贴图槽位时加 `--allow-raster`）。

### Step 3.5 · 全图盘点、同源生图美化与前后对照（默认环节，Route B）

矢量骨架通过机制依赖检查与几何检查后，先保存不可覆盖的 `baseline.scene.json` 和同尺寸 300 DPI `before.png`。此时是**落实与复核 Step 2 预先设计的视觉表达**，不是首次考虑图标与艺术性。使用 `plan-beautification --scene BASELINE --out INVENTORY.json` 盘点全部分组、模块、数据表示、机理图元及现有图标，结合蓝图中的逐机制视觉选择执行生成与精修。文字和公式保留原生可编辑矢量。清单并入 `visual_review.json`，每项决定 `retain / redraw / add / remove`，填写具体用途与理由，同时逐面板寻找遗漏的表达候选；发现布局没有为必要图标留空间时返回蓝图，不得把它缩成邮票以迁就旧布局。

1. **全面确定美化范围**：逐项判断哪些框内文字适合辅以具象表达、哪些旧图标需要重画、哪些有信息意义的局部图形需要新增、哪些装饰应删去。保留项说明已有表达为何足够；原文没有依据的结构、层数和趋势不得通过美化引入。只服务阅读层次的克制装饰可采用矢量处理，避免纯装饰堆砌。
2. **统一生图设计契约**：为所有需新增/重画的语义图标建立 `asset_slot`，锁定同一色板、线宽、圆角、平面维度与背景。用 `list-slots` 提取槽位；通过内置 `image_gen` 按槽位生成或编辑，已有图标重画时可提供原图与统一参考。保留完整提示词、生成/编辑方式、参考图及最终资产哈希。模型只负责局部素材，所有公式、文字、连线及科学拓扑继续由矢量画布管理。
3. **出版风格与清理**：纯白底、低饱和哑光平涂、微圆角；无装饰渐变、3D 高光、投影、卡通造型或伪文字。执行 `prepare-asset` 连通去底、裁切与 ≥300 DPI 核验，亲查白边/文字/画风；正确回嵌直接承托 `parent`，再重出 PDF/SVG/PNG/PPTX 并复核几何与箭头语义。
4. **全图与逐项前后对照**：运行 `compare-beautification --before before.png --after figure.png --output before_after.png` 生成**同尺度、不缩放**的并排证据。亲看美化前、后、对照图和最终物理尺寸；对整图与每个新增/重画/删除项记录前后观察、具体收益与是否退化，每个面板检查信息识别、风格一致、密度/留白和印刷清晰度。未解决的候选或退化项须返工；不得仅以“调用过生图”“已有一个新图标”或数量达标作为完成依据。
5. **少量变化必须说明充分性**：不设凑数图标配额。若最终只改一个小图标，必须以完整清单说明其余候选为何保留，并由独立视觉审阅人结合整图对照明确接受其充分性；不能以该小图标替代对全图的美化评估。无法证明整体收益时回到盘点和布局阶段。
6. **显式豁免**：仅纯定量/数学图无需具象素材，或内置生图能力/额度不可用时，可保留矢量原语；记录具体原因与工具失败证据。豁免生图不豁免全图盘点、前后对照、逐面板检查和独立审阅。有限次数针对性修订仍不改善时记录未解决项，不能签发全通过。

新计划采用 `figure_review_contract_version: 2`，顺序为 `mechanism_reviews → blueprint_contracts → figure_reviews`，使用 [语义审阅模板](templates/semantic_review.template.json)、[视觉对照模板](templates/visual_review.template.json)。执行 `check-figure-review` 后方可 `finish/review`；门禁同时检查原文义务、机制/依赖/完整路径覆盖、逐箭头语义、预留图标落实、整图艺术审阅、资产/版本哈希与前后证据。机器验证显式契约与证据身份，不能自动证明原文清单已穷尽或图已美观；这些须独立角色亲看判断，不能以几何或 PDF 零破坏 PASS 代替。

实验图可并行从已验证数据或实测取数绘制；缺逐轮/逐日数据时绝不补造曲线或误差带。

## Step 4 · 独立双关会签（科学盲读 + 视觉美学与几何）

新配色须由科学角色独立核对色彩语义、数据和图例，视觉角色独立审查原稿取色依据、真实尺寸下主次层级、灰度、所有信号及局部对比，交付保存 color_profile.json、最终场景和同尺寸对照。记录实测输出量、失败用例与复用边界。

新版排版必须审阅正式引擎实际产出的最终图。科学角色核对原文公式、缩写与反馈方向。视觉角色核对字体匹配依据、数学字形与横线、明暗和灰度、实际尺寸、全端点以及历史同尺寸对照。交付时附排版配置、字库身份、引擎记录及限制。保持编辑源和演示稿文字可编辑，说明轮廓公式与本机字体依赖。

作者对每项要求填实际证据，`finish` 后进入 `review_pending`。同一最终产物版本由两个角色会签：
1. **科学盲读角色（`science-blind-reader`）**：先只看最终物理尺寸成图，保存主线及逐箭头盲读；随后**先独立读原文并保存应出现的机制与依赖清单，再查看作者机制与映射**。逐项核对原文→机制→图面，填写 `mechanism_coverage`、`dependency_coverage` 和 `path_readback`。主动寻找**未画出的**输入、目标、权重转换、条件、排序、损失依赖、参数反馈和输出；完整路径从起点读到终点，检查悬空变量、断开的核心机制和被泛化框掩盖的必要运算。只检查已有箭头不构成完整性审阅。遗漏或无法从图读出的关键依赖使 `mechanism_completeness / dependency_coverage` 失败，即使现有箭头全部正确也不能签收。再逐箭头核对起终点、动作、信号与阶段；含糊或靠口头解释补全同样失败。报告绑定同一最终 scene、PNG、机制与独立原文清单。
2. **视觉美学与几何角色（`visual-geometry-reviewer`）**：必须对照 [design_self_prompt.md](references/design_self_prompt.md) 核验 `svg_validation.json`、`geometry_audit.json`（含 `connector_metrics` 与全部 `publication_flat` 审计）、`visual_review.json`、整图 `figure.png` 与 **250% 局部特写巡检图 `micro_crops.png`**（严禁只看全图忽略高密度局部或沿袭老区域的惯性漏洞），检查：① **线网驱动布局与零 hack**（连线严格遵守 Stage 边界绝不绕出外边距、无 U 形大折返与过度穿叉、主干 0 折直线为主、无微台阶/牙签线/贴脸双线/隐形锚点/悬空伪总线、实/虚线分层与标签归属清晰）；② **去 AI 味出版质感**（纯平哑光实色 0 渐变/0 透明阴影、克制微圆角/直角、60-30-10 低饱和配色与灰度安全、印刷字号达标、跨图风格统一）；③ **Step 3.5 全面盘点与前后收益（`visual_inventory`、`beautification_comparison`）**：核查全部元素均有决策、候选已解决、所有面板已评估，亲看基线/最终/同尺度对照及改动局部，逐项判断整体识别与出版质感有实际提升。只换一个小图标时独立判断充分性，不得仅沿用作者理由；④ **同源局部图标美化（`icon_enrichment`）**（图标线宽/倒角/哑光平涂与整图线框同源统一、无卡通/渐变/白边/接缝/幻觉文字、≥300 DPI，或核查显式豁免依据；若产出 `.pptx`，同步确认原生对象数、0 渐变降级与打开无错）。

**连线专项签收不可省略**：审阅人先只看图，逐条记录可见起终点、端点贴合、信号归属、交叉与框边分离的实际观察，再对照 scene 及机器结果；全部 connector ID 必须有结论和对应局部证据。机器 0 违规不得自动填为人工 PASS；任一悬空、错接或信号含糊即退回。旧版已发布而新发现漏检时，明确撤回旧验收，将旧产物与回执保存在 withdrawn，再对修订版重新独立会签；始终从原始论文重新增量回填。

任一方发现不通过，用 `fail` 提交失败报告及证据，作者 `reopen` 回到 Step 3 局部精修，撤回旧稿移入 `withdrawn/`，新 `attempt` 重新会签。通过后将合格图、编辑源（及可选 `.pptx`）复制到正式分区，生成绑定原稿与图 SHA-256 的 `placements.json`。

视觉角色还须独立判断整图的**构图层级、核心机制的视觉表达、留白与节奏、图标融合、实际印刷可读性**，填写 `art_assessments` 和逐机制 `visual_treatment_review`。不得以“无违规”“已有一个精美图标”或作者将其他候选全部标为保留作为艺术验收。机制缺失回到 Step 2A；机制表达或空间规划不足回到 Step 2B，`amend` 失效全部受影响下游，不能只修改审阅措辞而维持不充分的图面。

## Step 5 · 增量贴图及独立六项零破坏审计

运行 `python3 harness/cli.py patch-pdf --source ORIGINAL.pdf --placements PLACEMENTS.json --output PATCHED.pdf`。始终以唯一原始底稿副本为起点，在同一可见 ROI 原生 1:1 居中增量追加矢量图，保留原字节前缀和原 `/Info` 引用。

审计角色独立运行 `python3 harness/cli.py audit-preservation --source ORIGINAL.pdf --patched PATCHED.pdf --placements PLACEMENTS.json --out-dir QA --task-id TASK --reviewer AUDITOR`，验证全部 6 项当前证据：
1. 原有真实字形、字体、字号、位置、颜色及顺序 100% 一致；
2. 原图注、行号、表格、页框及原布局 100% 一致；
3. 原链接、注释、书签、ID 和实际 `/Info` 元数据引用 100% 一致；
4. 原字节前缀、对象及内容流完整保留，仅追加允许的图形与资源引用；
5. 144、300 DPI 逐页实测锁定 ROI 外像素差分 = 0；
6. 插图落位页码、居中坐标、原生尺寸及图注邻域清晰可读。

## Step 6 · 按正式分区交付

- `deliverables/patched_paper/`：通过六项审计的回填论文 PDF。
- `deliverables/figures/`：通过审阅的 1:1 矢量 PDF、可编辑 SVG 与 300 DPI 预览 PNG。
- `deliverables/editable_sources/`：已审的 `scene.json`、`mechanism.json`、`blueprint.json`、必要证据副本、素材/数据与可选零 PowerPoint 原生 `.pptx`；保留会签前确定的相对路径。
- `deliverables/qa_and_advisory/`：六项保留审计、缺失数据契约、原稿疑点建议与发布回执 `release.json`。

调试图、草稿放 `scratch/`，撤回历史放 `withdrawn/`。主协调者亲自查看最终渲染图、补图页和哈希后运行 `release`。

## 计划命令

门禁入口：`python3 paper-figure-workflow/scripts/workflow_guard.py --plan RUN/.workflow/plan.json`（`check-plan → begin → finish → review → release`，辅以 `fail`、`reopen`、`amend --reason --invalidate [--refresh-workflow]`）。
