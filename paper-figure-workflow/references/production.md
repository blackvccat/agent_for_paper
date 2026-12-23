迁移时复制完整模块目录，从模块根目录调用 CLI。目标论文和实际运行记录保存在各自的任务目录。

3.21 新稿须先执行[自主叙事和匿名复述](narrative.md)。先封存图内理解，再查看作者归纳或正文。重绘由 read_trace 的 recall 参数记录，旧版回查按原来的契约。

新稿同步执行[读图与分支复述](flow.md)。先依据论文区分方法、混合和纯比较图。重绘读者在 brief 前记录 read_trace，复核原文后提交逐支解读。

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
- 草稿在独立目录用 `render-scene --fast --summary`，保留正式物理尺寸、矢量输出、连线几何和端点检查，PNG 降至 144 DPI。正式证据在另一个目录完整渲染，包含 300 DPI 图、特写、叠图和所需 PPTX。禁止草稿覆盖正式证据。相同输入已验收时用 `verify-render` 重验，不重做制图。科学和视觉审阅并行，状态变更串行。
- 独立审阅默认一次集中列出全部阻碍及位置，作者一轮集中修复。局部修订不重做未改变的原文重建或素材生成；最终完整路径、全端点、整图人工审阅及六项保留审计仍须覆盖当前版本。连续两轮同一缺陷未消除时回到布局或工具根因，禁止只改报告措辞。
- 记录阶段耗时、渲染/导出/生图/审阅次数与证据复用情况。工具若无真实 token 计数，标明不可得；不得将文件体积、字数或调用次数冒充 token 节省比例。

## Step 1 · 环境体检、锁指纹、勘测和分诊

**自适应配色**。对新图用 `python3 harness/cli.py match-color --source ORIGINAL.pdf --out COLORS.json --summary` 统计原稿中的重复色相与来源。核对原页、图表类型和色彩所指，区分文献链接、定量图例、图像内容与版式。无可靠颜色证据时保守使用灰度，显式记录依据。原稿不可得的独立新图须记录人工色板及理由。已签发的旧场景原样复现。详见 [配色接口](color.md)。

**v3.6 科研排版**。新建论文配图应在布局前运行 `python3 harness/cli.py match-style --source ORIGINAL.pdf --out STYLE.json`，记录正文、数学字族及字号分布与真实源指纹。人工核对原稿页、图注与字体可用性。扫描件或未知字族须记录回退和人工选择。复现已签发的无配置旧图时保留原引擎。详见 [排版工具接口](typography.md)。

1. 运行 `python3 harness/cli.py doctor --json` 做非侵入式环境与模块完整性体检（默认被动探测浏览器，不触发沙箱弹窗；仅当显式需要使用 `chrome-html` 后端时再加 `--probe-chrome`）。
   为使新增机制/蓝图契约与编辑源可独立复现，在窄预检计划下准备逐字节相同的 `scratch/figure-1/evidence/original.pdf` 等必要原始证据副本，核对 SHA 后 `amend` 将原稿和副本同时锁为 protected inputs。模板中的该受保护路径须在启用完整计划前存在；不得在锁定后覆盖它。机制、蓝图、scene 及素材使用同一可移植文件树中的相对引用，会签前锁定，交付时逐字节复制并验证可重渲染。
2. 运行 `python3 harness/cli.py survey --source ORIGINAL.pdf --out-dir RUN/scratch/survey`。勘测识别可见文本层的 `Figure N:`、`Fig. N:`、`图 N`、`圖 N` 等，输出 `survey.json` 及标注 PNG。坐标采用可见页面左上角、1-based 页码、pt 长度。对扫描页、不同编号习惯和布局歧义，Agent 局部读页补全，保留可验证的坐标来源。无可证实原位槽时上报越界硬阻塞。
3. 逐图通读上下文后锁定分类：

| 分类 | 依据 |
|---|---|
| `method_derivable` | 原文、公式与原图注足以忠实画出机制或结构。 |
| `data_ready` | 有可追溯数值、单位、系列身份和绘图范围。 |
| `ref_digitize` | 有获准使用且足够清晰的原参考图。要实取、标定、叠加核验并保留误差；若需重建高颜值底图，可采用 `merge-text` 图字分离流程将活文字精准合并回纯矢量 SVG。 |
| `blocked_missing_data` | 缺关键数据或参考。记录图号、缺失项、精确槽位与所需 CSV/JSON 契约到 `scope.blocked_figures` 和独立建议，继续其余图。 |

写入前执行 `check-plan` 和 `begin`。Plan 合法变更走 `amend`（支持 `--refresh-workflow` 同步规则哈希并自动失效受影响下游）。

## Step 2 · 先还原完整机制，再编排科学与艺术蓝图

**2A · 无坐标还原。** 从图注、首次引用、目标小节、正文、公式、算法与实现说明提取读者必须理解的输入、动作、条件、输出及贡献路径。在 source_inventory.json、事实表与 mechanism.json 留足证据。节点、连线和义务数量随证据而定。仅当依赖在同一可见模块内能逐项读出时才合并。原文出现的公式不自动进入图面。

**并行提速**：`survey` 完成后，**立即并行启动**作者编写 `mechanism.json` 与独立 `science-mechanism-reviewer` **先只读原文保存 全部必要的核心义务清单**（`source_inventory.json`），待作者提交后再对照核查漏项、无依据补充与目标泄漏，填写 [机制审阅模板](../templates/mechanism_review.template.json)。原文不足以确定的中间变换须标明缺口。执行 `check-mechanism --mechanism M.json [--review R.json --reviewer ROLE]`；机制步骤必须通过独立会签，才可 `begin` 蓝图步骤。科学证据未解决时阻塞受影响图，不进入布局。

**2B · 先选择讲法。** 先按[正文阅读](method-reading.md)核实图注省略的细节。按[发散与收敛](divergence.md)完成构思、实绘小稿、独立盲读和作者选案。先运行 sketch-method、select-method，精绘前移除重复解释，按目标宽度执行 letter-method 或正式场景排版，核对最小标签、对象归属与必要图例。用 compose-method 重放证据。草图审阅和终审人员相互独立。正式蓝图按[方法设计](method-design.md)完整填写 explanation，在 agent_story 中绑定主张与实际场景。保持全部节点、依赖、图例和素材检查。执行 check-blueprint，fast 与 strict 的验收区别不变，正式场景以 scientific_contract.version 2 绑定已审记录。旧版自动候选按原规则重放。

**逐箭头语义契约**：蓝图与最终 scene 的每条 connector 都必须明确“起点对象 → 动作/传递内容 → 终点对象”、训练/推理阶段和原文位置。记录到 connector 的 `semantics`；双向箭头逐方向说明。优先连接实际运算、数据或参数模块。连接容器边界时，必须记录它代表的具体对象、容器代理理由，并在成图上就近标明关系。不得为了减少折点把 Update θ → Shared backbone θ 改画成两个无名大框之间的反馈。字段与验收报告见 [语义与美化验收契约](review_contracts.md)。

按三层忠实度边界设计：
- **硬事实**：严格遵循来源，核对必要的数学关系、输入/监督/推理/反馈路径、条件边界和实验数据，严禁捏造。
- **机制示意**：优先用直观图元（2.5D 张量堆叠、编码器模块、分组比例条带、双曲线分化示意、带平行四边形的真实几何向量图、趋势轨迹小图）替代大段纯文字方框，保持相对关系并注明示意性质。
- **纯视觉装饰**：严格遵守**顶会出版级「去 AI 味」美学宪法**（纯平哑光实色、由证据决定的配色、克制微圆角或直角、零装饰渐变、零半透明投影栈、极少折线、同源克制图标），只服务于阅读层级与印刷质感，绝不暗示未定义的网络层数或虚假趋势。

**内部骨架、拓扑反模式与 Stylist 自审门禁（无需打扰用户）**：在动笔写坐标前，先对照 [全场景自检提示词手册](design_self_prompt.md)（维度 1–5）做前置拓扑与反模式评议，在锁定的 ROI 物理尺寸内建立骨架蓝图并内部核对：① 完整闭环主线可一眼追踪，**相邻主阶段按端口齐平以实现 0 折点直线连接**；② 多对多交互、汇合/算子与多子图组图直接规划一等原语（`bidirectional: true` 单线双头箭头、`operator` 算子微节点、实体共享池、`panel_label`），**从源头杜绝隐形锚点框、悬浮无名 `divider` 伪总线与 `< 6 pt` 贴脸牙签线**；③ 并行阶段顶端平齐、纵向紧凑、留白呼吸均衡；④ 按目标顶会/顶刊选定唯一出版母版（`nature_editorial` / `neurips_ml` / `acl_compact` / `ieee_systems`），按语义分配层级并核验线型，允许中性单色或有依据的多色；⑤ 拓扑布局优先消灭 3 折以上绕边连线；⑥ 严格对齐原图注的编号与术语。修正蓝图后进入精绘。

## Step 3 · 顶会出版级声明式矢量画布与类 PPT 微调循环

在草图和交付稿共用作者自绘的识别特征。可从[原生图形接口](relay.md#design-和-sketch)取角色墨色和矢量组，布置边界、物件和标引。先按方法依赖规划端口、图标净空和题字，再描细节。核对同一主体跨场景是否可辨、近似颜色能否靠形状分开。禁止将局部指认线绑定为流程依赖。

在蓝图与场景中明确科学角色。架构图先区分科学身份、信号与重要性，保持正文和多数容器中性，选择性强调必要节点或方向，禁止按端点邻接自动染色。未获依据不自动推断论文贡献。分类图保持跨面板系列身份，连续图保留量纲、定义域与真实中点。不能改变原始数据、科学色标或有固定含义的颜色。排版后执行 `match-color --source ORIGINAL.pdf --scene TYPED.json --out SCENE.json --summary`，核对类型、角色、回退、目标背景对比度、灰度与同尺寸前后图。正式渲染验证配色绑定，颜色更改须重出证据并重新会签。几何合格无法替代颜色归属和可读性审阅。

在 Scene 中声明标题、正文和公式角色，使用 `match-style --source ORIGINAL.pdf --scene DRAFT.json --out SCENE.json --engine lualatex` 将识别结果锁入新场景。不得从论文、场景或外部文档执行任意 TeX。正式公式用本地 LuaLaTeX 与 unicode-math，试排可显式选择 MathText。字族、字号或引擎切换后重新运行 `measure-text` 与完整渲染，禁止静默降级或缩小到项目下限以下。审核正斜体、索引、数学符号对应关系和最小字形。检查实色、叠色、灰度可辨性与真实尺寸的整图效果。字体不覆盖的字符需明确报告。常规回合仅读取摘要和变动局部，保留全量文件供独立审阅。

以 ROI 物理尺寸设置 `canvas_pt`，以 `templates/scene.template.json`（v3 几何原语示例，不能直接当作已审科学结构）起步，绑定 Step 2 的机制与艺术蓝图，保留已预留的图标空间。**生成阶段与自动审计阶段必须严格遵守以下出版级设计红线**（完整逐项自查见 [design_self_prompt.md](design_self_prompt.md)）：
- **方法图分层优先**。所有主题执行[画前规划和画后自检](method-quality.md)。L1 阶段用细虚线或极浅无边底，L2 核心卡用深实线，L3 次级分组用浅灰细线或无框对齐。正式 `publication_flat` 场景保持零投影，用明度、线型和留白实现三层权重。原生工作台的短阴影仅用于允许投影的 L2 卡片。
- **四大顶会出版母版（`themes.py`）**：按目标发表媒介选一：`nature_editorial`（Nature/Science/Cell，分组 0 pt / 卡片 1.5 pt）、`neurips_ml`（NeurIPS/ICML/ICLR/CVPR，分组 2 pt / 卡片 2.5 pt）、`acl_compact`（ACL/EMNLP/KDD/SIGIR，分组 1.5 pt / 卡片 2 pt）、`ieee_systems`（IEEE/OSDI/SOSP/S&P，分组 0 pt / 卡片 1 pt，黑白灰度打印 100% 可读）。
- **线框克制化（去渐变、去透明、控圆角、禁隐形锚点）**：
  - 思维框、模块卡与阶段容器一律使用**纯平不透明哑光实色**（`gradient: false`, `opacity: 1.0`, `elevation: 0`），**禁用装饰性背景渐变、半透明底色与半透明投影栈**（渐变仅允许用于真正编码连续数值的 colorbar/热图），默认不用 SaaS 粗 `accent_bar`，按上面的三级权重分配容器线型与留白；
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
- 渲染前可先运行 `python3 harness/cli.py measure-text --scene SCENE.json` 按实际字体、换行、内边距和布局约束实测 `text`/`math` 宽高与最小字形字号（即时拦下嵌套下标 `< 6 pt` 与 `group_bars < 26 pt` 溢出）；
- 微调循环使用 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH --fast`（跳过叠图、特写与 PPTX 编译，快速收敛到 0 违规）；
- 定稿与会签前执行完整 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH [--backend auto|rich-svg-pymupdf|chrome-html] [--export-pptx]`，产出全部 1:1 `figure.pdf`、`figure.svg`、300 DPI `figure.png`、`debug_overlay.png`、`micro_crops.png`、`svg_validation.json`、`geometry_audit.json` 与可选 `figure.pptx`。
- 正式审阅前运行 `python3 harness/cli.py verify-render --scene SCENE.json --out-dir FINAL --source ORIGINAL.pdf`。核对同次渲染的图、字库、原稿、所有图像输入、配色、端点、可选 PPTX 和 PDF 重渲染像素。科研公式的绑定场景需使用 LuaLaTeX。独立无源图省略 `--source`。旧输出缺少证据时保留原件，在新目录重绘并重新审阅。
- 审阅报告可用 `python3 harness/cli.py init-review --plan PLAN --step STEP --role ROLE --out OUT.json --kind self-check|review|semantic|visual` 自动生成带准确 SHA-256、相对路径与全量 ID 的 `pending` 骨架，作者与审阅人专注填写实质观察判断；Step 4 双关会签**强制并行派发** `science-blind-reader` 与 `visual-geometry-reviewer`。
- 交付打包可运行 `python3 harness/cli.py package-deliverables --plan PLAN --out-placements SCRATCH/placements.json`，自动逐字节复制正式图、编辑源（含相对素材与机制/蓝图/原稿副本）和 QA 报告，生成绑定 SHA-256 的 `placements.json` 并验证交付目录可独立复现。
- **必须亲自查看 `figure.png`、`debug_overlay.png` 和 `micro_crops.png`**，并核对 `svg_validation.json`（零未授权栅格、唯一稳定 ID、无 NaN）与 `geometry_audit.json`（0 越界/溢出/重叠/碰撞、字号达标，以及 **0 装饰渐变、0 透明阴影、0 超限圆角、0 隐形锚点、0 牙签短线、0 平行贴脸线、0 悬空伪总线、0 微台阶折弯、0 超限折线**）。按实测坐标局部微调，循环重出直至 0 违规且局部放大 250% 仍达顶刊印刷质感。
- 若需单独导出原生可编辑 `.pptx`（零 PowerPoint 软件依赖，保留复合路径镂空、虚线数组与从后往前深度），运行 `python3 harness/cli.py export-pptx --svg FIGURE.svg --output FIGURE.pptx`（当图内含明确声明的透明局部贴图槽位时加 `--allow-raster`）。

### Step 3.5 · 逐项核实表达、素材证据与同尺度对照

矢量骨架通过机制依赖检查与几何检查后，先保存不可覆盖的 `baseline.scene.json` 和同尺寸 300 DPI `before.png`。此时是**落实与复核 Step 2 预先设计的视觉表达**，不是首次考虑图标与艺术性。使用 `plan-beautification --scene BASELINE --out INVENTORY.json` 盘点全部分组、模块、数据表示、机理图元及现有图标，结合蓝图中的逐机制视觉选择执行生成与精修。文字和公式保留原生可编辑矢量。清单并入 `visual_review.json`，每项决定 `retain / redraw / add / remove`，填写具体用途与理由，同时逐面板寻找遗漏的表达候选；发现布局没有为必要图标留空间时返回蓝图，不得把它缩成邮票以迁就旧布局。

1. **全面确定美化范围**：逐项判断哪些框内文字适合辅以具象表达、哪些旧图标需要重画、哪些有信息意义的局部图形需要新增、哪些装饰应删去。保留项说明已有表达为何足够；原文没有依据的结构、层数和趋势不得通过美化引入。只服务阅读层次的克制装饰可采用矢量处理，避免纯装饰堆砌。
2. 按[素材边界](asset-policy.md)区分原生图元、实证影像和概念插画。模型只处理获准的非证据性局部概念槽。照片、截图、实验输出、数值图、需要准确复现的真实对象、图例和拓扑均不得送入生图或生成式编辑。预留素材槽需明确 asset_kind 和 allow_generation，实证槽绑定已保护原件，缺证阻塞。
3. 对概念槽用 list-slots 后以内置 image_gen 生成或编辑。保留提示词、参考和原始输出。用 prepare-asset --asset-kind concept_icon 或 concept_schematic 核实最终尺寸和印刷分辨率。检查局部画风、文字污染、白边和透明接缝。禁止用该工具清理实证图。纯原生方案允许零生成，定量图和示意图均核验 plot_provenance。
4. **全图与逐项前后对照**：运行 `compare-beautification --before before.png --after figure.png --output before_after.png` 生成**同尺度、不缩放**的并排证据。亲看美化前、后、对照图和最终物理尺寸；对整图与每个新增/重画/删除项记录前后观察、具体收益与是否退化，每个面板检查信息识别、风格一致、密度/留白和印刷清晰度。未解决的候选或退化项须返工；不得仅以“调用过生图”“已有一个新图标”或数量达标作为完成依据。
5. **少量变化必须说明充分性**：不设凑数图标配额。若最终只改一个小图标，必须以完整清单说明其余候选为何保留，并由独立视觉审阅人结合整图对照明确接受其充分性；不能以该小图标替代对全图的美化评估。无法证明整体收益时回到盘点和布局阶段。
6. 若原生表达已充分，说明保留原因，允许不做生成式修改。不能用工具失败理由替代科学证据。变更预留槽需先修订蓝图并重新核验，最终不保留占位。所有路线仍执行同尺度对照、盘点和独立审阅。

新版使用 init-review 生成含 explanation_review 的报告骨架。新计划采用 `figure_review_contract_version: 2`，顺序为 `mechanism_reviews → blueprint_contracts → figure_reviews`，历史模板只供字段参考。执行 `check-figure-review` 后方可 `finish/review`；门禁同时检查原文义务、机制/依赖/完整路径覆盖、逐箭头语义、预留图标落实、整图艺术审阅、资产/版本哈希与前后证据。机器验证显式契约与证据身份，不能自动证明原文清单已穷尽或图已美观；这些须独立角色亲看判断，不能以几何或 PDF 零破坏 PASS 代替。

实验图可并行从已验证数据或实测取数绘制；缺逐轮/逐日数据时绝不补造曲线或误差带。


## Step 4 · 执行 [独立双审细则](independent-review.md)

## Step 5 · 增量贴图及独立六项零破坏审计

运行 `python3 harness/cli.py patch-pdf --source ORIGINAL.pdf --placements PLACEMENTS.json --output PATCHED.pdf`。始终以唯一原始底稿副本为起点，在白底、无原有内容与交互区域的同一可见 ROI 原生 1:1 居中增量追加矢量图，保留原字节前缀和原 `/Info` 引用。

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


## 整页验收

适用于新生成的图稿展示页、前后对照页及相应 HTML。原论文页面、原图注、证据原文与单独的技术审计报告不套用此页面生成器。保留原稿，不得删除论文已有说明。独立单图也须在成品尺度盲读，不靠外加段落补足含义。

1. 先把图做完整。术语、必要条件、示意标识、单位及范围直接放在相应对象旁。图外仅允许可选的短面板标记。不要加页脚段落、额外图注、网页说明或悬浮提示。用户要求的详细说明另交。源对象中的任务样例和原始文本不是解释性文案，不得为通过检查擅改。
2. panels.json 只含 width_pt 和 panels 数组。每项的 pdf 为相对该配置文件的 path 与 sha256。可选 heading 只接受短 ASCII 面板名，其他语言用 A、B 等中性编号，图内仍用原语言。保持同宽比较，核对缩放比例。用已核验的独立单页 PDF，原生标签保留同目录下的报告。若是多幅艺术构图，先在原生场景内完成，整页检查不规定方法图布局。
3. 用 CLI 输出固定的 PDF、HTML、PNG 及 page.json。审阅前运行整页重放。原生标签疑似长解释、可提取的长段或静态页面异常须先核查。文本检测只是筛查，无法理解转曲文字或栅格中的语义，必须看渲染实物。复用版本需使用相同渲染环境。若原始证据含长文本而被拦截，保留原件并单独展示原始证据，不能删改数据来规避验收。

```sh
python3 -B harness/cli.py compose-page --layout panels.json --out-dir sheet
python3 -B harness/cli.py audit-page --pdf sheet/comparison.pdf
```

4. 计划在独审步骤声明 delivery_pages 为清单路径数组，如 ["sheet/page.json"]。把该文件和同目录的 comparison.pdf、comparison.html、page.png 全列为步骤输出，锁定配置和各面板。whole_page 为自检和两个独立角色的必检项，均在该项 evidence 中引用最终 PDF 和 HTML。计划使用其他目录时仍需声明同组文件，不得另名绕开审阅。门禁核对整页重放和证据。不得用 fast 自动签收。原位回填仍需单独保真审计。


单张独立方法图用 [分批执行](compact.md) 合并确定性命令。同一步的受保护副本可以在新建隔离目录时与原稿一次绑定。打包从签收的蓝图递归核验研究稿及其校样，缺件、冲突和越界均阻断。独立图清单不依赖 PDF 槽位。签发前从交付目录重绘。

有隔离能力的独立单图按 [短上下文分工](relay.md) 使用本地阶段门禁，主协调只发送索引。开发和生产分开计量。


## 新计划读图要求

先测原文可用宽度和引用位置。授权重排必须保存不可变原稿、候选整页、两位独审和最终字节核验。见[读图与版式验收](communication.md)。


## 科学与审美

按 [科学问题与艺术设计](studio.md) 在读文阶段决定证据粒度与读者任务，在候选阶段比较同尺度不同读法。不得套固定图形。每个新计划终审均附独立 studio 记录。原生定量层的 CSV 和研究声明先登记 protected_inputs，保持与最终 SVG 一致。
