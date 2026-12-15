# Agent for Paper

**v3.24.0-harness** · [下载正式版](https://github.com/blackvccat/agent_for_paper/releases/tag/v3.24.0) · [发布说明](CHANGELOG.md) · [工作流契约](paper-figure-workflow/SKILL.md) · [输入输出清单](module.json)

把论文中的问题、方法与数据做成可编辑科研图。适合需要讲清方法、重画统计图，或在没有 LaTeX 源码时为 PDF 补图的作者。保留原论文语言。默认只做获准的图稿，正文、图注和排版调整需单独授权。

**What you get** — One local toolkit for manuscript figures, method diagrams, plots, editable artwork and audited PDF placement. Install Python dependencies once, then use one of the host integrations below. Models, reader sessions and TeX are supplied separately. Drafts stay unapproved until independent scientific and visual review. Run commands in a new checkout, never a folder containing private papers.

## 第一次安装

适用于能读写本地文件和执行命令的 Agent。推荐 Python 3.12、Git 和一份只含发行代码的目录。以下为 macOS / Linux 终端命令。可以直接下载上方标签的完整源码包，解压后从第二步开始。请勿只下载 SKILL.md。

### 1. 获取固定版本

```sh
git clone --branch v3.24.0 --depth 1 https://github.com/blackvccat/agent_for_paper.git agent-for-paper-v324
cd agent-for-paper-v324
```

### 2. 检查文件并创建独立环境

```sh
python3 paper.py verify
python3 paper.py setup
python3 paper.py doctor --summary
```

确认版本为 `3.24.0-harness`，状态为 `pass`。首次 setup 通过 pip 下载依赖，在用户目录创建独立环境，不需要 sudo，也不修改系统 Python。以后在同一账户下用 `python3 paper.py`，不必激活环境。离线可使用 `python3 paper.py setup --wheelhouse /path/to/wheels`，目录要包含当前系统、架构和 Python 版本的全部依赖包。已有兼容环境可以跳过 setup，设置 `PAPER_FIGURE_PYTHON` 指向解释器的绝对路径。

### 3. 选择一个入口

在上面的干净目录执行对应命令。插件市场会复制整个插件目录。**不要从带有论文、凭据、运行记录或虚拟环境的开发目录注册本地市场。** 关闭旧会话并在论文工作目录打开新会话。每个宿主只用一种安装方式。

**Codex CLI** · [官方插件说明](https://developers.openai.com/codex/plugins/build/)

```sh
codex plugin marketplace add "$PWD"
codex plugin add paper-figure-in-place-patcher@agent-for-paper
```

在技能列表选择 `paper-figure-in-place-patcher:paper-figure-workflow`。部分界面显示短名 `$paper-figure-workflow`。若本机曾单独装过同名旧技能，先在宿主里停用旧入口并保留备份。确认实际加载的技能路径和 doctor 版本。

**Claude Code** · [官方插件说明](https://code.claude.com/docs/en/plugins-reference)

```sh
claude plugin marketplace add "$PWD"
claude plugin install paper-figure-in-place-patcher@agent-for-paper
claude plugin list
```

在 Claude Code 输入 `/paper-figure-in-place-patcher:paper-figure-workflow`，接着写任务说明。普通网页聊天如无本地命令执行和文件系统，无法运行这套插件。

**其他支持 SKILL.md 的 Agent** · [跨宿主执行细则](paper-figure-workflow/references/hosts.md)

```sh
python3 paper.py install-skill "/absolute/path/to/skills"
```

将示例路径换成宿主实际的技能父目录。命令在其中新建 `paper-figure-workflow`，按校验清单复制完整运行时，拒绝覆盖旧技能。搬迁时保留隐藏目录 `.runtime`，新机器重新运行 setup。若宿主无法访问隐藏目录，直接让它读取完整仓库的 [AGENTS.md](AGENTS.md)，从论文目录用 `python3 "/absolute/plugin/paper.py" --help`。插件没有内置模型、密钥或远程绘图服务。

### 4. 试用

> 请用 paper-figure-workflow 读取我提供的论文方法正文。先检查宿主能力、原文证据与最终栏宽。比较不同的构图，让我从输入跟到每个关键输出。按论文语言出一张可编辑的主图，先不要改论文。给我终稿尺寸预览、独立双审结果或尚缺的条件。

| 条件 | 可以完成的工作 |
| --- | --- |
| 只有文件和命令权限 | 运行诊断、数据核对和工具测试。没有看到成图不能宣称视觉通过 |
| 能读图、读论文、执行命令 | 自主设计、绘制、校验和预览。没有生图能力时可完全用矢量 |
| 还能提供隔离的审稿会话 | 从匿名复述开始，分别审科学和美术。两位均通过才可进入正式交付，原位补图另需授权和保真审计 |
| 有可靠的宿主用量记录 | 报告实际开发与生产消耗。内置冷启动计量依赖 Codex 会话日志，其他宿主缺数据时明确标为不可得 |

统一的是证据、排版和验收门槛。不同模型仍会选择不同画法。每个宿主都应实际查看成图，拒绝把安装成功、机器检查通过或双角色自评当成双审。

### 5. 验收、升级和排障

- **公式与完整验收**需要另装 TeX Live 的 LuaLaTeX、fontspec、amsmath、unicode-math 和 luaotfload。可用 `PAPER_FIGURE_LUALATEX` 指向可执行文件，独立精简树可用 `PAPER_FIGURE_TEXLIVE` 指向含 bin、texmf-dist、texmf-var 的根目录。doctor 只探测程序。安装后在插件外的新目录运行以下两条命令，查看合成稿的 patched.pdf 和 audit/preservation.json。工具测试没有真人或模型审阅。
- **找不到 Python 环境**时确认宿主与安装终端使用同一账户、HOME 和绝对路径。默认路径为 `~/.local/share/agent-for-paper`，可用 `PAPER_FIGURE_HOME` 指定独立目录。中断后如发现半安装环境，请使用新的空目录。Windows 可在 WSL 中按 Linux 步骤试装。本版实测平台为 macOS。
- **升级或回滚**先完成旧任务，保留旧目录和锁定的 SKILL.md。新版本解压到新目录，运行 verify、setup 和试装。用宿主的插件管理界面卸载旧插件并移除同名本地市场，再按步骤 3 注册新目录。通用技能需先把旧目录完整移出扫描范围。回滚可重新注册旧版。旧稿不能直接沿用新版签收。
- **卸载**通过宿主移除插件和本地市场。单独复制的技能只需移出扫描范围。私有环境和公式缓存位于上述用户目录，确认无其他宿主使用后再移除。项目数据请单独保留。
- **隐私**执行本地脚本无需提交论文给仓库。Agent 及生图服务的数据处理方式取决于宿主。未经许可不要外传稿件。发现问题可附版本、操作系统、去除个人路径后的 doctor 摘要与合成样例复现步骤，避免附上原稿和完整会话日志。

```sh
PLUGIN="$PWD"
CHECK=$(mktemp -d)
cd "$CHECK"
python3 "$PLUGIN/paper.py" self-test --summary --require-all --log acceptance.log
python3 "$PLUGIN/paper.py" smoke-test --out-dir demo
```

## 工作原理

下文面向开发者和高级用户。使用启动器时将 `python harness/cli.py` 换成 `python3 "$PLUGIN/paper.py"`，将守门脚本换成 `python3 "$PLUGIN/paper.py" guard`。所有输入和输出按工作目录或所属计划解析。直接调用 harness 时须使用已装依赖的 Python。

## 创新表达和视觉验收

方法图先按[分组与排线](paper-figure-workflow/references/flow.md)用 `trace-method --require-layout` 重放主线、作用域、分支与回传。只对不承载事实的[局部概念插图](paper-figure-workflow/references/asset-policy.md)开放内置生图。含 PNG 的场景用 `logic-proof` 对照完整图与撤去可选插图后的图。

作者以同一问题比较实画稿。用 `art-proof` 核查去字结构、实际墨色、灰度焦点和局部细节。科学与视觉读者分别说明表达收益、代价、颜色归属与每处风险。任一人存在未解疑点即退回。允许强色、多类别和简洁经典图形。[严格执行方案及字段](paper-figure-workflow/references/art-proof.md)

## 版面、颜色和数据表达

先读正文，再运行 `python3 harness/cli.py plan-layout --source paper.pdf --page 3` 测量版心。双栏主图优先通栏，实际位置须经整页核验。用 `study-contrast` 检查差异、区间和灰度风险。数据稿比较两种同源表达，读者分别核查最后一稿的视觉取舍和科学含义。[字段和示例](paper-figure-workflow/references/composition.md)

## 科学问题与视觉设计

[Studio 的使用、证据边界与双审](paper-figure-workflow/references/studio.md)适用于概念、定量、定性和混合图。Agent 读原文后决定如何讲清楚结论，自主安排版式和色彩。用 `studio profile` 检查单位与缺失，`studio render` 将有来源的测量投影到自绘 SVG，`studio verify` 回放对应关系，`studio view` 比较小尺寸、灰阶和去字稿。工具不替代审稿人。

[方法图的输入与输出](paper-figure-workflow/references/flow.md)由作者沿一个真实例子设计。用 `trace-method` 检查箭头、条件与正文依赖。独立读者须复述整条路径。纯定量比较保留自己的标尺。

[视觉叙事与无图注复述](paper-figure-workflow/references/narrative.md)要求作者从文中找到能改变结果的那一步，让读者在图上看到依据。用 `story-method` 导出匿名图，分别记录两名读者在看正文前的复述，逐项核对未读出、误读和准确读出的部分。没有固定版式。

## 生产独立计量

在新主会话运行 `python3 harness/cli.py production start --batch RUN --manifest JOB.json`。主会话只协调。新论文使用 compact，复验通过且研究问题、版式和图注均不变的重绘可使用 redraw。两条路径都保留作者自由构图与独立审阅。结束后从其他线程运行 `production account --batch RUN --out REPORT.json`。详见[冷启动和用量口径](paper-figure-workflow/references/budget.md)。本工具不调用外部模型 API，不按输出字符数估算费用。

## 先定位，再画图

原文如何解释方法、读者何时需要这张图、该处版式允许多宽，共同决定图面。读者可以否决全部构思。用 `ink-proof` 看遮字后还读得到什么，再删除一处关键图形检查结论是否变化。新稿逐项追溯正文证据。授权重排时，用整份论文预览做双审并校验实际栏边、引文与标题区域。参见[审阅与版式契约](paper-figure-workflow/references/communication.md)。

## 单张独立方法图

按[短上下文分工](paper-figure-workflow/references/relay.md)用新主会话调度原文、设计、画布、交付四个独立作者线程。先通过 relay 绑定实际角色，使用批量构思和盲审，再用 session-usage 单独复核会话树。

按[分批流程](paper-figure-workflow/references/compact.md)运行 compact start，保留原文防漏、草图盲读和终稿独立双审。实际字号与标题关系参与检查。打包校验研究稿依赖并从交付源重绘。usage 支持通过 --phase-plan 与 --author-thread 按步骤回执拆分实际响应。无计数不报告节省比例。

## 交付整页检查

新增 `compose-page` 和 `audit-page`。图中保留短标与必要量表。比较页不附加解释段。独立双审看最终 PDF 和网页，修改页面后重验。原稿已有图注不动。见[整页操作与计划约束](paper-figure-workflow/references/production.md)。

## 科研排版与图注

先确定最终排版宽度，按原论文校准字族和字号，优先保留短标签、必要条件与图例。新增 `letter-method` 为原生 SVG 标签生成可编辑稿和字形轮廓。再将 `--lettering` 与对应矢量稿交给 `compose-method` 重放。详见[排版说明](paper-figure-workflow/references/typography.md)。

## 先看不同画法，再精绘一张

针对新方法图，Agent 从正文提炼 6–10 个读者问题和构图设想，挑出 3–4 张真正画成小稿。独立读者先在比较板辨认对象变化，作者再据此取舍。只精绘一张，保留科学与视觉两位独立终审。无需将整份论文、草图源码或旧对话重复传给审阅者。

[命令、证据格式、适用范围与失败处理](paper-figure-workflow/references/divergence.md) · `sketch-method` → `select-method` → `letter-method` → `compose-method`

## 让 Agent 从方法正文设计画面

先读图注与相关正文，核清输入、条件和目标，再用原生矢量绘制。read-method 取本地 PDF 的指定页，compose-method 把自拟方案、引文与图元对应起来。它们不调用外部模型。旧版 explore-method 仅用于可选的启发式预览。

[阅读步骤、命令与蓝图衔接](paper-figure-workflow/references/method-reading.md)

仓库随附 19 个 OpenType 文件。字体来源和指纹在 [fonts/manifest.json](fonts/manifest.json)，许可和上游说明随各字体目录提供。字体以西文和数学为主，扫描页、未知字体和中文混排需人工核对。

## v3.10 怎样从论文得到可读的方法图

用原文机制记录比较两到三种不同构图，先确定读者需要复述的操作与结果。保留论文原语言。方法总览可省略全部公式，关键表达逐项绑定出处。按实际编码安排样线、类别、量表或直接标注。支持完全原生矢量方案。模型仅可处理非实证的概念图，真实影像、实验数据与需要精确复现的内容必须追溯原件。

使用已通过原文防漏审阅的机制图，运行以下命令。两个 JSON 输出均须使用新路径。中间由作者选择方案、填写蓝图并完成场景与正式渲染。

```sh
python3 harness/cli.py design-options --mechanism mechanism.json --out options.json --summary
python3 harness/cli.py check-blueprint --blueprint blueprint.json
python3 harness/cli.py audit-method --scene scene.json --out audit.json --summary
```

[方法设计](paper-figure-workflow/references/method-design.md) · [图例与直标](paper-figure-workflow/references/legend-policy.md) · [素材边界](paper-figure-workflow/references/asset-policy.md)。历史 v2 记录可按原规则快照回查，新任务需增加 explanation 并重做受影响的审阅。第三方样图与本地论文不随包分发。

## v3.9 的审阅稿与成本核对

针对已有场景可单独运行 `python harness/cli.py audit-palette --scene runs/demo/v1.json --summary`。自动标记结构层的冷暖对、高彩度蓝紫、多色浅底分区、默认色循环和过多彩色线路。自动配色优先用有依据的单一强调或中性结构，数据系列单独编码。审阅时须解释保留的搭配。详见[取色证据与复核界限](paper-figure-workflow/references/color.md#识别模板化搭配)。

在布局文件旁输出新场景以保持素材相对路径。以下命令自动匹配字体和颜色、测量、正式导出、复验原稿和画面，生成 `measure.json`、`signal_audit.json`、`palette_review.json` 等证据。保留原有版面语义和专门审阅步骤，命令不会代签或回填。失败时按错误所指检查局部，修订请换新路径。

```sh
python harness/cli.py prepare-proof --source runs/demo/original.pdf --layout runs/demo/layout.json --scene runs/demo/v1.json --out-dir runs/demo/proof-v1 --export-pptx
```

架构图缺乏可靠的同类颜色依据时使用中性线框。指定同类参考图区、明确强调对象及信号语义的方法见 [配色接口](paper-figure-workflow/references/color.md)。旧版冻结输出仍按各自的绑定版本复算。

协调者用短索引交接，按岗位读取生产和审阅细则。用量统计只读取显式指定的本地 JSONL，重复传入 `--log` 可纳入全部独立线程。示例中的根轮次标识须换成实际值。

```sh
python harness/cli.py usage --root-turn-id ROOT_TURN_ID --log main.jsonl --log science.jsonl --log visual.jsonl --summary
```

统计按 response_id 去重，支持 Unix 秒 `--since` 含起点、`--until` 不含终点。去掉摘要可查看线程分项。总量包含缓存输入，另列未缓存输入加输出，不折算价格。缺少匹配记录返回 unavailable 和退出码 2。不能凭已提交文件推断遗漏的线程、实际账单或全流程节省比例。旧版目标计数窗口可能另有压缩口径。请勿将会话日志放入源码或分发包。

## 从场景到审阅稿

先把论文副本放在 `runs/demo/original.pdf`。依据正文、图注和可信数据准备 `runs/demo/layout.json`，可参考 [场景模板](paper-figure-workflow/templates/scene.template.json)。CLI 需要明确的图元、几何布局和科学语义。自动取色不会替作者决定论文的创新点，也不会补造缺失的实验数据。

```sh
D=runs/demo
python harness/cli.py survey --source "$D/original.pdf" --out-dir "$D/survey"
python harness/cli.py match-style --source "$D/original.pdf" --scene "$D/layout.json" --out "$D/typed.json" --summary
python harness/cli.py match-color --source "$D/original.pdf" --scene "$D/typed.json" --out "$D/final.json" --summary
python harness/cli.py measure-text --scene "$D/final.json" --summary
python harness/cli.py render-scene --scene "$D/final.json" --out-dir "$D/draft" --fast --reuse-draft --summary
python harness/cli.py render-scene --scene "$D/final.json" --out-dir "$D/full" --export-pptx --summary
python harness/cli.py verify-render --scene "$D/final.json" --source "$D/original.pdf" --out-dir "$D/full"
```

保留场景之间的相对路径。`match-style` 和 `match-color` 拒绝覆盖既有输出，迭代时请换新文件名。`--summary` 缩短终端输出，预检问题最多展示前五条，去掉该参数可查看详情。试排保留物理尺寸和连线几何检查，预览为 144 DPI。重复试排可加 `--reuse-draft`，仅当场景、依赖、素材、字形及全部本地输出均通过核对才复用。仅限可信本地草稿。正式渲染请用独立目录，以免覆盖已审证据。`verify-render` 重新核对文件、端点、素材、字库、源稿身份及 PDF 在 300 DPI 下的实际像素。若 PPTX 输出到了别处，加上 `--pptx 文件路径`。

勘测支持中英文图注、双栏与旋转页面。无可见文字层的页面列入 `textless_pages`，图号冲突或槽位重叠的候选必须人工复核。当前没有 OCR。仅向经确认的白底空白区域贴入静态单页图。插图含批注、交互链接或表单时须先核对并将可见内容固化为图形。原稿上的链接和批注保留不变。

- **排版**　独立判断正文和数学字体，支持五种配置。PDF 和 SVG 中的科研字形转为矢量轮廓。修改公式请编辑场景里的 LaTeX 重新渲染。PPTX 保留普通文字框，数学公式为矢量形状，播放设备需要安装所选字体。
- **配色**　架构图通过 `color_intent.roles` 指定需要强调的对象。分类图使用稳定的 `series_id`。连续图声明真实的数值域，发散图还需注明中点。颜色依据不足时默认采用灰度。审阅 `color_profile.json` 和实际成图，避免仅靠色相传递信息。
- **成图**　主要文件为 `figure.pdf`、`figure.svg`、300 DPI 的 `figure.png` 和可选的 `figure.pptx`。还会生成几何报告、SVG 校验、调试叠图及局部特写。科学图可保留显式声明的位图素材。

## 独立审阅与原位回填

正式任务从 [计划模板](paper-figure-workflow/templates/plan.template.json) 开始，按 [SKILL.md](paper-figure-workflow/SKILL.md) 锁定原稿、图槽和证据范围。默认 `fast` 流程保留独立机制复核、科学盲读和视觉几何审阅。CLI 负责校验输入、文件身份和证据覆盖，审稿人负责检查科学含义与真实尺寸下的可读性。

1. 勘测空白区域，核对图注和上下文。没有可证实的空白槽位时停止该图的原位回填。
2. 核对机制与蓝图，再制图。检查全图、灰度样张、连线两端、交叉和图例。双审通过后用 `package-deliverables` 打包。
3. 用 `patch-pdf` 从原始论文增量生成新 PDF。独立运行 `audit-preservation` 核对字形、版式、链接与元数据、原有对象和内容流、144/300 DPI 图槽外像素及实际落位。通过后签发交付记录。

## 复核已签发的任务

```sh
python paper-figure-workflow/scripts/workflow_guard.py --plan runs/demo/.workflow/plan.json verify-release
```

此命令复算交付文件、各步签收、审阅证据、受保护输入与发布回执。历史稿可用 `--workflow-snapshot` 提供原计划中锁定的规则文件，哈希须与签发时一致。复核不会重签、自动补齐缺失的审稿意见或改变历史状态。独立回归时再运行 `audit-preservation` 复测实际像素。
