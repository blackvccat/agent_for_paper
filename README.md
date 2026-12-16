# Agent for Paper

**v3.37.0-harness** · [下载 v3.37.0](https://github.com/blackvccat/agent_for_paper/releases/tag/v3.37.0) · [发布说明](CHANGELOG.md) · [工作流契约](paper-figure-workflow/SKILL.md) · [输入输出清单](module.json)

把论文中的问题、方法与数据做成可编辑科研图。适合需要讲清方法、重画统计图，或在没有 LaTeX 源码时为 PDF 补图的作者。保留原论文语言。默认只做获准的图稿，正文、图注和排版调整需单独授权。

**What you get** — One local toolkit for manuscript figures, method diagrams, plots, editable artwork and audited PDF placement. Install Python dependencies once, then use one of the host integrations below. Models, reader sessions and TeX are supplied separately. Drafts stay unapproved until independent scientific and visual review. Run commands in a new checkout, never a folder containing private papers.

## v3.37 先画清机制，再选择版式

方法图需要同时看清全程、核心操作与对象变化。作者读完正文就在草图中安排证据、作用依据和前后状态。图内可原位对照同一对象，也可用共享位置展示逐轮筛选。作者决定表达形式。两名读者需各自从封存的无提示首读中找出对应解释。既有正式生产的原文覆盖与双审继续生效。

离线试排已有画稿时，给下方 compose-flow 命令增加 `--plan plan.json` 绑定原文和构思。省略时只做几何试排。[流程及数据示例](paper-figure-workflow/references/design-run.md#方法图的三个层次)。

## v3.36 方法细节与同篇风格

作者从决定不同结果的条件入手，把关键操作展开在原对象内部。重复的部件共用本篇轮廓、色彩角色和字号。离线试排导出的 art.json 可用 `--reuse-art 同篇目录/art.json` 带到同一 PDF 的后续场景。另一篇从它自己的研究对象重新构思。[局部展开与同篇复用](paper-figure-workflow/references/design-run.md#局部展开与同篇复用)。

## v3.35 方法图的构图与走线

分支多、局部可以独立移动时，作者画出各对象的局部图形，明确每条信号和端口。引擎按稿件的实际栏宽尝试不同排法，保留原字号，按完整路径、连续空白和绘图高度比较。读者仍有独立否决权。连续物理场景或共用坐标的数据图仍可完全自由构图。

已有局部场景 JSON 时，运行 `python3 paper.py compose-flow --source paper.pdf --pages 1,3,4 --scene scene.json --out study-new`。页码换成自己稿件的版式参考页与方法页。此命令只做离线构图，输出试稿、同宽对照与可编辑场景。[准备场景与读懂排版数据](paper-figure-workflow/references/design-run.md#空间编排)。

## v3.34 自主设计试验

方法图从最难解释的关系开始。作者可以在六个原创局部中选择构图手法，或另想一套。放大图引用当前部件，跨阶段的对象共用同一身份，筛选结果可沿用原坐标。没有按学科或论文名匹配的版式。

任何宿主均可先运行 `python3 paper.py visual-studies --out studies.png` 查看视觉练习。按需加 `--only relay gap` 等参数。完全离线，输出到新文件。练习不含原论文图，也不进入成稿。详见[参考来源与用法](paper-figure-workflow/references/design-run.md)。

在安装目录运行 `python3 paper.py design --auto --source manuscript.pdf --out study-new`。授权读取论文后使用新的输出目录。作者自选视觉语言，画出不同构思，独立读者根据有字和去字实图提出取舍。初稿可以直接继承草图中成组的可编辑图形。

有合适的非证据性绘画对象且已获授权时加 `--concept-art`。这一版把可选的画稿研究提前到选稿之前。作者此时能看到实际绘画、轮廓比例和墨色样本，再安排画面。生图服务只接收匿名概念描述。没有合适对象或没有权限时采用原生矢量。核对 `receipt.json` 区分实际采用、仅供研究和未生成。

一次校样和两位读者独立复述、核对原文的规则不变。用 `python3 paper.py design --out study-new --verify` 复验本次图、审阅和用量。试验不会回填。详见[绘图与兼容性](paper-figure-workflow/references/design-run.md)。

## v3.30 兼容路径

以一次 design --auto 启动。作者先看原文、发散和画草图，再设计可组合的场景和模块间的连接。渲染器处理字宽、纸面边界、路由和局部材料。原稿与校样合计至多两次画布回复。保留独立首读和对照正文两步，首次双审结束即停止。对于 --concept-art，生成素材只在作者自绘的轮廓内作为印刷材质使用。默认仅绘制矢量。见[运行与范围](paper-figure-workflow/references/design-run.md)。

## 兼容的 v3.29 工作流

主图的插画要参与叙事。在描述一次操作时，把插画身份绑定到具体参与者，保留其矢量替身和单独的状态标记。跨阶段平移可直接继承身份。程序验证只有被登记的替身被覆盖，屏蔽插画时仍须按端口、动作和标签讲清机制。旧图例仅保留兼容读取。见[主体插画](paper-figure-workflow/references/design-run.md#主体插画)。

从新的宿主会话或终端发起一次 design --auto。长对话的重复上下文属于宿主费用，插件无法清空已有对话。每次自动设计额外输出 costs.json，分列实际调用、会话、均值、峰值、分阶段消耗与缺口。内置生图费用未报告时保留未知。

作者先根据方法决定哪些身份需要跨步骤辨认、什么变化必须画清、哪几条线路必须分开。可以给同一身份绘制专属矢量造型，从作者选色派生文字、线和底色，用带缺口的边框、开放边线或自绘轮廓组织逻辑。图内指认用无箭头引线，实际传递用有方向的连线。同一对象在多个状态中可用 `carry` 保留未变的属性，用 `junction` 明确分支汇合点。可选的概念插画有独立安全区，移除后仍须读得出所有结论。用法见[视觉身份与图标](paper-figure-workflow/references/design-run.md#视觉身份与图标)。

先读原文并画三张对照小稿。选稿时给出每种输出如何产生、各对象出现在哪里、轮廓和标记分别代表什么。编辑器支持按字形实测布置带缺口的组框、自由形状、局部刻线、对象端口和折线。任何画法均由作者依据这篇论文选择。

在空白项目中使用下方命令。命令会把选定的论文内容交给已登录的 Codex，并在新的工作目录中隔离作者和两位读者。不要把开发对话、旧图或布局提示交给作者。仅在同意生成概念素材时使用 `--concept-art`。适合的生成画稿嵌入方法中的实际参与对象。素材容易误导时仅作参考。读取 `receipt.json` 确认实际使用方式。所有计量只覆盖命令内已登记的模型调用。模型服务未报告的图片用量和宿主会话另外说明。

这是设计试验。退出码 2 时查看 `receipt.json` 和错误信息，区分待修改与中途中断。即使读图试验获得通过，论文回填仍需完成正式生产审查。请从 [使用说明](paper-figure-workflow/references/design-run.md) 了解输出、复核和恢复方式。

## 按文章设计的插画与矢量图层

第一轮构思就确定美术方向。先测原稿字体、版心和用墨，再根据对象如何变化来提出几种不同画法，分别试画、比较。构图、媒介、物件和配色由本轮作者决定。含数字、公式、路径和科学对象的原生图层可以独立检查。授权使用概念插画时，可让安装了内置生图工具的 Codex 额外生成一次非证据性素材页，保存完整素材及放置证据。调用会产生用量。没有授权时省略 `--concept-art`。

```sh
python3 paper.py design --auto --concept-art --source manuscript.pdf --out fresh-study
```

## 在空白 Codex 会话里验证自主设计

在当前源码目录安装依赖后执行以下两条命令。第一条调用已登录的 Codex CLI，会向模型提供所选论文正文和本次图稿并消耗 token。确认资料可用于该服务。第二条在本机复查结果，无需调用模型。

```sh
python3 paper.py design --auto --source paper.pdf --out study-01
python3 paper.py design --verify --out study-01
```

给出一份带文本层的论文，选择尚不存在的输出目录。可用 `--pages 1,3,4` 限定正文范围。图像扫描件、依赖原始图像或精密数据的工作请用完整取证流程。一次调用独立运行正文阅读与草图、评议、选稿、绘制、两人匿名复述和各自核对。新主会话只负责方法和构思，外层无需逐步询问进度。没有给定布局。查阅 `explore/board.png`、`canvas/figure.pdf`、`canvas/objects.png`、`blind/`、`reconcile/` 和 `usage.json`。审阅要求修改时返回非零状态并保留作品。`--auto` 在否决后自动进行一次知情返修和复核。进程退出后查阅 `receipt.json` 和 `stages.csv`，无需轮询。省略 `--auto` 时，完成双审但被退回的试稿可执行一次 `python3 paper.py design --refine --out study-01`，原两位读者知情复核并分开记账。运行失败时检查 `usage.json` 的完整性。试读通过后仍需单独完成正式交付和论文回填审查。详见[设计、艺术和计量契约](paper-figure-workflow/references/design-run.md)。

## 第一次安装

以下命令安装 v3.37.0。插件内部版本号为 `3.37.0-harness`。

适用于能读写本地文件和执行命令的 Agent。推荐 Python 3.12、Git 和一份只含发行代码的目录。以下为 macOS / Linux 终端命令。可以直接下载上方标签的完整源码包，解压后从第二步开始。请勿只下载 SKILL.md。

### 1. 获取固定版本

```sh
git clone --branch v3.37.0 --depth 1 https://github.com/blackvccat/agent_for_paper.git agent-for-paper-v337
cd agent-for-paper-v337
```

### 2. 检查文件并创建独立环境

```sh
python3 paper.py verify
python3 paper.py setup
python3 paper.py doctor --summary
```

确认版本为 `3.37.0-harness`，状态为 `pass`。首次 setup 通过 pip 下载依赖，在用户目录创建独立环境，不需要 sudo，也不修改系统 Python。以后在同一账户下用 `python3 paper.py`，不必激活环境。离线可使用 `python3 paper.py setup --wheelhouse /path/to/wheels`，目录要包含当前系统、架构和 Python 版本的全部依赖包。已有兼容环境可以跳过 setup，设置 `PAPER_FIGURE_PYTHON` 指向解释器的绝对路径。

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

**Gemini CLI** · [扩展安装](https://geminicli.com/docs/extensions/) · [Agent Skills](https://geminicli.com/docs/cli/skills/)

先完成上面的 Python 环境配置。在干净源码目录运行下列命令，确认安装提示后重启 Gemini CLI。

```sh
gemini extensions install "$PWD"
gemini extensions list
gemini skills list
```

也可直接从仓库安装扩展。两种方式只选一种，Python 依赖仍需按第二步配置。

```sh
gemini extensions install https://github.com/blackvccat/agent_for_paper --ref v3.37.0
```

在论文所在目录运行 `gemini`，用 `/skills list` 确认存在 `paper-figure-workflow`。可直接输入「使用 paper-figure-workflow 阅读本目录 paper.pdf，先给出核心操作和证据，再画可编辑的方法图试稿，暂不回填。」首次使用时按提示确认技能和本地文件访问。扩展可用 `gemini extensions uninstall agent-for-paper` 卸载。

Gemini CLI 负责阅读、构思和看图，本地工具负责编排、排版及检验。独立双审需要两个真正隔离的读者。缺少条件时仅交付未审批试稿。上面的 `design --auto` 是 Codex CLI 专用实测试验。Gemini 网页聊天无法直接安装此本地扩展。请遵守所在机构的稿件与模型服务使用规则。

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
