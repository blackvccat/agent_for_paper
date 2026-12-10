---
name: paper-figure-workflow
description: Restore figures in place in a source-less academic PDF, or produce standalone publication-grade figures from supplied evidence. Uses the local paper-figure-in-place-patcher v3 harness for doctor diagnostics, caption and slot survey, high-aesthetic vector scene rendering (with optional headless Chrome and zero-PowerPoint native PPTX export), post-vector visual review and local semantic-slot icon beautification (Route B), static SVG validation, independent blind-read & stylistic review, incremental PDF placement, and six-point preservation checks.
metadata:
  version: "3.4.0-harness"
  figure_review_contract_version: 2
---

# 论文原位补图工作流（v3.4 Agent Harness 模块）

`module.json` 描述调用契约，`harness/cli.py` 执行全部本地确定性操作，本文件规定 Agent 的六阶段全自动闭环（中间无需人工介入，仅遇越界硬阻塞才暂停上报或记录阻塞）。业务规则、证据和原稿保护随目标任务的 `.workflow/plan.json` 保存。默认主链路完全离线，使用 Python 3.9+、PyMuPDF、Pillow、matplotlib（可选 `fontTools` + `python-pptx` 实现零 PowerPoint 原生 `.pptx` 导出）；门禁脚本仅用 Python 标准库。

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

## Step 1 · 环境体检、锁指纹、勘测和分诊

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

**2A · 无坐标机制还原与独立漏项审阅。** 完整阅读目标小节、首次引用、前后段落、公式、算法、实现说明和原图注。先以原文为起点形成 `source_inventory.json`、事实表和 `mechanism.json`，此时不选三列/双排等布局，不写坐标或图元。登记输入、预处理、监督目标、预测量、中间变换、损失、控制量、参数更新、最终输出及训练/推理边界；每项记录来源，尤其明确“谁依赖谁、传什么、用于哪一步”。按论文贡献登记完整的 `required_paths`，覆盖关键机制节点和依赖，不能用几个模块名称代替机制还原。

使用 [机制模板](templates/mechanism.template.json) 与 [独立原文清单模板](templates/source_inventory.template.json)。独立 `science-mechanism-reviewer` **先只读原文，保存自己的完整性清单，再读作者机制图**，检查遗漏、无依据补充、目标泄漏与不确定证据，填写 [机制审阅模板](templates/mechanism_review.template.json)。原文不足以确定的中间变换须标明缺口，不能为画图猜一个转换。执行 `check-mechanism --mechanism M.json [--review R.json --reviewer ROLE]`；机制步骤必须通过独立会签，才可 `begin` 蓝图步骤。科学证据未解决时阻塞受影响图，不进入布局。

**2B · 机制驱动布局与艺术设计。** 用 [蓝图模板](templates/blueprint.template.json) 把每个机制节点映射到计划图元，把每条依赖映射到具体连接或同一计算模块内可见的运算/公式。每条关键贡献路径必须在主图或连通的放大子图中可追踪；禁止把决定损失、门控或更新的变量放成孤立知识框。监督量须与对应目标计算建立关系，优化反馈须明确实际参数范围。先证明机制覆盖完整，再安排坐标和端口；不能为了少折线、字号或对齐删掉必要的中间运算。

蓝图同时记录 `art_direction`：阅读顺序、贡献焦点、视觉层级、布局理由、留白与配色目的。逐机制选择**语义图标、原生机理示意、数据图、数学表达或简洁文字模块**，避免整张图退化成同质白框加长句。适合具象表达的输入实体、模态、转换过程等，在精绘前预留 `asset_slots`：真实 `parent`、物理 bbox、最低可读尺寸、语义用途、机制 ID 和统一画风；不能排满后再塞一个小图标。没有必要的装饰不用凑数，但所有候选必须逐项决定，核心贡献不能全部用文字框代替。

执行 `check-blueprint --blueprint B.json [--scene SCENE.json]`。蓝图由独立设计审阅人签收后再进入画布；成图通过 `scientific_contract.version: 2` 绑定已审机制与蓝图的路径和哈希。字段与门禁详见 [审阅契约](references/review_contracts.md)。

**逐箭头语义契约**：蓝图与最终 scene 的每条 connector 都必须明确“起点对象 → 动作/传递内容 → 终点对象”、训练/推理阶段和原文位置。记录到 connector 的 `semantics`；双向箭头逐方向说明。优先连接实际运算、数据或参数模块。连接容器边界时，必须记录它代表的具体对象、容器代理理由，并在成图上就近标明关系。不得为了减少折点把 Update θ → Shared backbone θ 改画成两个无名大框之间的反馈。字段与验收报告见 [语义与美化验收契约](references/review_contracts.md)。

按三层忠实度边界设计：
- **硬事实**：严格遵循来源，覆盖公式符号、输入/监督/推理/反馈路径、条件边界和实验数据，严禁捏造。
- **机制示意**：优先用直观图元（2.5D 张量堆叠、编码器模块、分组比例条带、双曲线分化示意、带平行四边形的真实几何向量图、趋势轨迹小图）替代大段纯文字方框，保持相对关系并注明示意性质。
- **纯视觉装饰**：严格遵守**顶会出版级「去 AI 味」美学宪法**（纯平哑光实色、低饱和 60-30-10 色板、克制微圆角或直角、零装饰渐变、零半透明投影栈、极少折线、同源克制图标），只服务于阅读层级与印刷质感，绝不暗示未定义的网络层数或虚假趋势。

**内部骨架、拓扑反模式与 Stylist 自审门禁（无需打扰用户）**：在动笔写坐标前，先对照 [全场景自检提示词手册](references/design_self_prompt.md)（维度 1–5）做前置拓扑与反模式评议，在锁定的 ROI 物理尺寸内建立骨架蓝图并内部核对：① 完整闭环主线可一眼追踪，**相邻主阶段按端口齐平以实现 0 折点直线连接**；② 多对多交互、汇合/算子与多子图组图直接规划一等原语（`bidirectional: true` 单线双头箭头、`operator` 算子微节点、实体共享池、`panel_label`），**从源头杜绝隐形锚点框、悬浮无名 `divider` 伪总线与 `< 6 pt` 贴脸牙签线**；③ 并行阶段顶端平齐、纵向紧凑、留白呼吸均衡；④ 按目标顶会/顶刊选定唯一出版母版（`nature_editorial` / `neurips_ml` / `acl_compact` / `ieee_systems`），60% 白/浅灰留白 + 30% 低饱和结构色（≤ 3 核心色相）+ 10% 单一强调色；⑤ 拓扑布局优先消灭 3 折以上绕边连线；⑥ 严格对齐原图注的编号与术语。修正蓝图后进入精绘。

## Step 3 · 顶会出版级声明式矢量画布与类 PPT 微调循环

以 ROI 物理尺寸设置 `canvas_pt`，以 `templates/scene.template.json`（v3 几何原语示例，不能直接当作已审科学结构）起步，绑定 Step 2 的机制与艺术蓝图，保留已预留的图标空间。**生成阶段与自动审计阶段必须严格遵守以下出版级设计红线**（完整逐项自查见 [design_self_prompt.md](references/design_self_prompt.md)）：
- **四大顶会出版母版（`themes.py`）**：按目标发表媒介选一：`nature_editorial`（Nature/Science/Cell，分组 0 pt / 卡片 1.5 pt）、`neurips_ml`（NeurIPS/ICML/ICLR/CVPR，分组 2 pt / 卡片 2.5 pt）、`acl_compact`（ACL/EMNLP/KDD/SIGIR，分组 1.5 pt / 卡片 2 pt）、`ieee_systems`（IEEE/OSDI/SOSP/S&P，分组 0 pt / 卡片 1 pt，黑白灰度打印 100% 可读）。
- **线框克制化（去渐变、去透明、控圆角、禁隐形锚点）**：
  - 思维框、模块卡与阶段容器一律使用**纯平不透明哑光实色**（`gradient: false`, `opacity: 1.0`, `elevation: 0`），**禁用装饰性背景渐变、半透明底色与半透明投影栈**（渐变仅允许用于真正编码连续数值的 colorbar/热图），默认不用 SaaS 粗 `accent_bar`，改用细实线/虚线分组框（`0.6–0.85 pt`）与清晰无衬线标题层级；
  - 圆角严格受控：**分组框 `≤ 2.5 pt`（Nature/IEEE 用 `0–1.5 pt`），功能卡片 `≤ 3.0 pt`（推荐 `1.5–2.5 pt`）**，杜绝 6–10 pt 气泡/App 卡片大圆角；
  - **严禁隐形假锚点框与悬空伪总线**：禁止 `fill="none" + stroke="none"` 空 `box` 充当连线端点，禁止用无标签、上下出头的 `divider` 拼装多路总线；多路汇合/广播须使用 `operator` 算子微节点或带边框标题的实体共享池。
- **逻辑链路极简规则（少折线、禁微台阶、禁牙签线与贴脸双线）**：
  - **语义优先，先齐版、再连线**：几何限制不能成为更换真实端点或省略关系含义的理由；如发生冲突，重排布局。相邻主阶段前向流默认 **0 折点纯直线**；分支/局部反馈优先 **≤ 1 折（干净 L 型）**，跨区闭环最多 **≤ 2 折**；超过 2 折时必须重排拓扑（如将全局输入转为顶/底通栏总线），禁止硬绕 3 折以上包边线；
  - **严禁微台阶、牙签短线与平行贴脸线**：禁止 `< 8 pt` 折段与小错位 Z 折弯；禁止总长 `< 12 pt`、箭头 `< 2.5 pt` 或箭头占线长 `> 35%` 的牙签线；禁止独立平行连线间距 `< 6 pt`——双向交流一律使用原生 **`bidirectional: true`** 单线双头箭头；
  - **实线主干 + 细虚线辅助**：主数据流用实线（`1.0–1.25 pt`），辅助/反馈/旁路用细虚线（`dashed: true`, `0.75–0.9 pt`），箭头采用 Bang Wong 出版级实心小三角（禁用开口 V 形箭头）。
- **通用学术机理原语与活文字**：优先使用 `operator`（`add`/`mul`/`concat`/`avg`/`split`/`gate` 汇合算子节点）、`panel_label`（多子图 `a, b, c` 或 `(a), (b)` 角标）、`tensor_stack`、`encoder_block`、`group_bars`、`dual_curve`、带平行四边形的 `vectors`、`mini_plot` 和合并后的单对象矢量 `math`；实验子图去多余网格线、采用 L 型半框轴与就近直标。

运行 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH [--backend auto|rich-svg-pymupdf|chrome-html] [--export-pptx]`：
- 同步产出 1:1 `figure.pdf`、可编辑 `figure.svg`、300 DPI `figure.png`、`debug_overlay.png`、`micro_crops.png`（250% 自动高密度局部特写巡检图）、`svg_validation.json`、`geometry_audit.json`（含 `connector_metrics` 与全部 `publication_flat` 自动审计结果，以及可选原生可编辑 `figure.pptx`）。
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

作者对每项要求填实际证据，`finish` 后进入 `review_pending`。同一最终产物版本由两个角色会签：
1. **科学盲读角色（`science-blind-reader`）**：先只看最终物理尺寸成图，保存主线及逐箭头盲读；随后**先独立读原文并保存应出现的机制与依赖清单，再查看作者机制与映射**。逐项核对原文→机制→图面，填写 `mechanism_coverage`、`dependency_coverage` 和 `path_readback`。主动寻找**未画出的**输入、目标、权重转换、条件、排序、损失依赖、参数反馈和输出；完整路径从起点读到终点，检查悬空变量、断开的核心机制和被泛化框掩盖的必要运算。只检查已有箭头不构成完整性审阅。遗漏或无法从图读出的关键依赖使 `mechanism_completeness / dependency_coverage` 失败，即使现有箭头全部正确也不能签收。再逐箭头核对起终点、动作、信号与阶段；含糊或靠口头解释补全同样失败。报告绑定同一最终 scene、PNG、机制与独立原文清单。
2. **视觉美学与几何角色（`visual-geometry-reviewer`）**：必须对照 [design_self_prompt.md](references/design_self_prompt.md) 核验 `svg_validation.json`、`geometry_audit.json`（含 `connector_metrics` 与全部 `publication_flat` 审计）、`visual_review.json`、整图 `figure.png` 与 **250% 局部特写巡检图 `micro_crops.png`**（严禁只看全图忽略高密度局部或沿袭老区域的惯性漏洞），检查：① **逻辑链路克制度与零 hack**（主干 0 折直线、无微台阶/牙签线/贴脸双线/隐形锚点/悬空伪总线、实/虚线分层与标签归属清晰）；② **去 AI 味出版质感**（纯平哑光实色 0 渐变/0 透明阴影、克制微圆角/直角、60-30-10 低饱和配色与灰度安全、印刷字号达标、跨图风格统一）；③ **Step 3.5 全面盘点与前后收益（`visual_inventory`、`beautification_comparison`）**：核查全部元素均有决策、候选已解决、所有面板已评估，亲看基线/最终/同尺度对照及改动局部，逐项判断整体识别与出版质感有实际提升。只换一个小图标时独立判断充分性，不得仅沿用作者理由；④ **同源局部图标美化（`icon_enrichment`）**（图标线宽/倒角/哑光平涂与整图线框同源统一、无卡通/渐变/白边/接缝/幻觉文字、≥300 DPI，或核查显式豁免依据；若产出 `.pptx`，同步确认原生对象数、0 渐变降级与打开无错）。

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
