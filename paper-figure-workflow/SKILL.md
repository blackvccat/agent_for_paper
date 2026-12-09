---
name: paper-figure-workflow
description: Restore figures in place in a source-less academic PDF, or produce standalone publication-grade figures from supplied evidence. Uses the local paper-figure-in-place-patcher v3 harness for doctor diagnostics, caption and slot survey, high-aesthetic vector scene rendering (with optional headless Chrome and zero-PowerPoint native PPTX export), static SVG validation, independent blind-read & stylistic review, incremental PDF placement, and six-point preservation checks.
metadata:
  version: "3.2.0-harness"
---

# 论文原位补图工作流（v3.2 Agent Harness 模块）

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
2. 运行 `python3 harness/cli.py survey --source ORIGINAL.pdf --out-dir RUN/scratch/survey`。勘测识别文本层的 `Figure N:` / `Fig. N:`，输出 `survey.json` 及标注 PNG。坐标采用可见页面左上角、1-based 页码、pt 长度。对扫描页、不同编号习惯和布局歧义，Agent 局部读页补全，保留可验证的坐标来源。无可证实原位槽时上报越界硬阻塞。
3. 逐图通读上下文后锁定分类：

| 分类 | 依据 |
|---|---|
| `method_derivable` | 原文、公式与原图注足以忠实画出机制或结构。 |
| `data_ready` | 有可追溯数值、单位、系列身份和绘图范围。 |
| `ref_digitize` | 有获准使用且足够清晰的原参考图。要实取、标定、叠加核验并保留误差；若需重建高颜值底图，可采用 `merge-text` 图字分离流程将活文字精准合并回纯矢量 SVG。 |
| `blocked_missing_data` | 缺关键数据或参考。记录图号、缺失项、精确槽位与所需 CSV/JSON 契约到 `scope.blocked_figures` 和独立建议，继续其余图。 |

写入前执行 `check-plan` 和 `begin`。Plan 合法变更走 `amend`（支持 `--refresh-workflow` 同步规则哈希并自动失效受影响下游）。

## Step 2 · 读原文、建事实表与 Stylist 骨架自审

完整阅读目标小节、首次引用、前后段落、公式和原图注。对图中的对象、箭头、公式及数值建双向映射：图元素指向原始来源，原文依赖图解释的每个关键机制反查到图元素。

按三层忠实度边界设计：
- **硬事实**：严格遵循来源，覆盖公式符号、输入/监督/推理/反馈路径、条件边界和实验数据，严禁捏造。
- **机制示意**：优先用直观图元（2.5D 张量堆叠、编码器模块、分组比例条带、双曲线分化示意、带平行四边形的真实几何向量图、趋势轨迹小图）替代大段纯文字方框，保持相对关系并注明示意性质。
- **纯视觉装饰**：主题色板、卡片柔和渐变、轻量矢量投影、顶部细彩条、步骤编号徽章、本地统一线风科研图标，只服务于阅读层级与美感，绝不暗示未定义的网络层数或虚假趋势。

**内部骨架与 Stylist 自审门禁（无需打扰用户）**：在锁定的 ROI 物理尺寸内建立骨架蓝图，内部核对：① 完整闭环主线可一眼追踪；② 并行阶段顶端平齐、纵向紧凑、留白呼吸均衡；③ 信号色板语义清晰（如前向流 / 训练监督与更新 / 验证历史控制）；④ 图元丰富度足够，没有“满屏白框堆文字”；⑤ 严格对齐原图注的编号与术语。修正蓝图后进入精绘。

## Step 3 · 高颜值声明式矢量画布与类 PPT 微调循环

以 ROI 物理尺寸设置 `canvas_pt`，以 `templates/scene.template.json`（v3）起步：
- 选用内置学术主题（`academic_editorial` / `nature_clean` / `neurips_vivid` / `ieee_crisp`），搭配柔光线性渐变（自动注入 PDF Type-2 纯矢量轴向渐变，0 栅格污染）、轻量多层矢量投影（`elevation: 1|2`）、顶部彩条（`accent_bar`）、徽章（`badge`）、微渐变/虚线分隔（`divider`）与内置极简科研图标（`icons.py`）。
- 优先使用丰富机理图元（`tensor_stack`、`encoder_block`、`group_bars`、`dual_curve`、带平行四边形的 `vectors`、`mini_plot`）和合并后的单对象矢量 `math`，杜绝公式拆段引起的基线台阶。
- 连线使用锚点端口 + 圆角正交折线（`corner_radius_pt`）或平滑三次贝塞尔曲线（`style: "curved"`），必要时开启 `auto_bridge` 留白区分跨越与汇合，确保 0 非必要交叉。

运行 `python3 harness/cli.py render-scene --scene SCENE.json --out-dir SCRATCH [--backend auto|rich-svg-pymupdf|chrome-html] [--export-pptx]`：
- 同步产出 1:1 `figure.pdf`、可编辑 `figure.svg`、300 DPI `figure.png`、`debug_overlay.png`、`svg_validation.json`、`geometry_audit.json`（可选原生可编辑 `figure.pptx`）。
- **必须亲自查看 `figure.png` 和 `debug_overlay.png`**，并核对 `svg_validation.json`（零未授权栅格、唯一稳定 ID、无 NaN）与 `geometry_audit.json`（零越界、零框溢出、零框重叠、零线文/线框碰撞、字号达标）。按实测坐标局部微调，循环重出直至 0 违规且视觉达到顶会发表质感。
- 若需单独导出原生可编辑 `.pptx`（零 PowerPoint 软件依赖，保留复合路径镂空与从后往前深度），运行 `python3 harness/cli.py export-pptx --svg FIGURE.svg --output FIGURE.pptx`（当图内含明确声明的透明局部贴图槽位时加 `--allow-raster`）。

### Step 3.5 · 纯矢量骨架后局部语义插槽生图美化（可选，Route B）

当纯矢量骨架已通过 Step 3 的 **0 违规几何审计**后，若图中存在高表现力具象图标槽位（如金融多日特征矩阵、神经编码器模块、生物/化学/机器人结构示意等），可触发局部美化而不破坏任何矢量精度：
1. **锁骨架、提槽位**：在 `scene.json` 目标对象上标注 `asset_slot`（含 `semantic_subject`、`palette`、`style`、`fallback_primitive`），运行 `python3 harness/cli.py list-slots --scene SCENE.json --out SCRATCH/slots.json` 导出精确尺寸、宽高比与强约束提示词契约。
2. **仅局部调用生图技能（严禁重绘整图）**：调用宿主 Agent 的生图技能（如 `image-generator` / Codex 生图技能）按槽位逐一生成孤立图标；硬约束：**纯白底（`#FFFFFF`）、锁死当前主题色板、零任何文字/字母/数字、无外框与外投影**。文字、公式、数据曲线与连线 100% 留在矢量层。
3. **本地确定性透明抠图与 DPI 质检**：运行 `python3 harness/cli.py prepare-asset --input RAW.png --output CLEAN.png --bbox X0 Y0 X1 Y1 --min-dpi 300`。工具自动执行**仅连通四边外框的泛洪去底**（绝不误抠图标内部白色高光）、抗锯齿边缘去白边羽化、紧凑透明裁切、等效分辨率 ≥300 DPI 校验（超 900 DPI 时高质量 LANCZOS 缩放控制体积）。
4. **原位回嵌与原生 PPTX 兼容**：将清洗后的透明 PNG 填回 `scene.json` 对应槽位（`type: "image"`, `fit: "contain"`），重新执行 `render-scene --export-pptx`，自动将矢量图形、活文字与独立透明图标图片对象按精确 Z 序写入 `figure.pdf` / `figure.svg` / `figure.png` / `figure.pptx`。
5. **优雅降级**：若处于离线环境或无生图额度，保留 `fallback_primitive` 纯矢量原语，流程零阻塞继续推进。

实验图可并行从已验证数据或实测取数绘制；缺逐轮/逐日数据时绝不补造曲线或误差带。

## Step 4 · 独立双关会签（科学盲读 + 视觉美学与几何）

作者对每项要求填实际证据，`finish` 后进入 `review_pending`。同一最终产物版本由两个角色会签：
1. **科学盲读角色（`science-blind-reader`）**：先只看最终物理尺寸成图，记录无需口头补充即可读出的完整主线，再对照原小节、公式与原图注核查事实闭环与无幻觉。
2. **视觉美学与几何角色（`visual-geometry-reviewer`）**：核验 `svg_validation.json`、`geometry_audit.json` 与实际高分渲染图，检查 Stylist 视觉层次、留白舒适度、连线整洁度、印刷字号及跨图风格统一（若产出 `.pptx`，同步确认原生对象数与打开无错）。

任一方发现不通过，用 `fail` 提交失败报告及证据，作者 `reopen` 回到 Step 3 局部精修，撤回旧稿移入 `withdrawn/`，新 `attempt` 重新会签。通过后将合格图、编辑源（及可选 `.pptx`）复制到正式分区，生成绑定原稿与图 SHA-256 的 `placements.json`。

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
- `deliverables/editable_sources/`：可编辑 `scene.json`、素材/数据与可选零 PowerPoint 原生 `.pptx`。
- `deliverables/qa_and_advisory/`：六项保留审计、缺失数据契约、原稿疑点建议与发布回执 `release.json`。

调试图、草稿放 `scratch/`，撤回历史放 `withdrawn/`。主协调者亲自查看最终渲染图、补图页和哈希后运行 `release`。

## 计划命令

门禁入口：`python3 paper-figure-workflow/scripts/workflow_guard.py --plan RUN/.workflow/plan.json`（`check-plan → begin → finish → review → release`，辅以 `fail`、`reopen`、`amend --reason --invalidate [--refresh-workflow]`）。
