# Agent for Paper

**CAP V8 · 卡内插画。** 先读[卡内科学插画与图标复用](paper-figure-workflow/references/motifs.md)。每篇主动构思不同的主物件，在 brief.illustration.motifs 记录身份、计数和操作。独立选择 flow.emphasis。先读 references 的 task_prompt 和 illustration_prompt，后查 study 的 motifs。多图自动运行 figures motifs --svg 联看，结合去字稿判读。保留同一对象的身份，替换含义不同的重复图标。仅审图或只要提示词时保持原范围。


**[v3.65.0-harness 正式版](https://github.com/blackvccat/agent_for_paper/releases/tag/v3.65.0)** · [安装与升级](#第一次安装) · [发布说明](CHANGELOG.md) · [工作流契约](paper-figure-workflow/SKILL.md) · [输入输出清单](module.json)

把论文中的问题、方法与数据做成可编辑科研图。适合需要讲清方法、重画统计图，或在没有 LaTeX 源码时为 PDF 补图的作者。保留原论文语言。默认只做获准的图稿，正文、图注和排版调整需单独授权。

**What you get** — One local toolkit for manuscript figures, method diagrams, plots, editable artwork and audited PDF placement. Install Python dependencies once, then use one of the host integrations below. Models, reader sessions and TeX are supplied separately. Drafts stay unapproved until independent scientific and visual review. Run commands in a new checkout, never a folder containing private papers.

## 快速开始

[下载固定版完整源码](https://github.com/blackvccat/agent_for_paper/archive/refs/tags/v3.65.0.zip) 或按[安装步骤](#第一次安装)获取发行目录。保留隐藏目录、字体、图形引擎和工作流。安装后在新的论文目录调用 `paper-figure-workflow`。

> 请阅读当前目录中的论文，按论文版心自主设计一张方法图和一张结果图。先画出关键操作和定量对比，再组合、检查并交付可编辑校样。没有完成两位读者的独立审阅前保留为草稿。

普通调用使用 `figures` 工作台。宿主承担阅读、设计、观察与修订。只有宿主提供获准的图像工具时，才能生成非证据插画。缺少该能力时使用原生矢量并说明区别。科学数据、文字和连接关系由本地工具绘制。仓库不含用户论文、私人素材或模型账号。

同一份稿源和素材可以复绘。另选论文重新设计时，作品仍需在实际印刷尺寸下审阅。跨设备交接须保留所选版本、工作台目录、原始素材与对应论文，并遵守材料授权。

## 一句话制图

在载入本仓库项目规则的 Codex 会话中，提供论文后可以直接说“帮我画 Figure 2，沿用上一版的颜色”。助手先核对材料，自行组织任务并继续制图。说“只审图”或“只写提示词”时会保留你的操作范围。方法图工作台的 references 会把逐图任务写入工作台 prompts 目录，返回 task_prompt。改动目标或色卡时另存新记录。

另一账号可打开同一项目。若需要在其他论文项目复用，可以在这份仓库根目录运行以下命令一次。

~~~bash
python3 paper.py install-skill "$HOME/.agents/skills"
~~~

macOS 也可双击仓库根目录的 `Install-Paper-Figures.command` 完成同一操作。安装到当前系统用户的 Codex 本地发现目录，已存在同名目录时停止，不覆盖。新机器还需具备本项目的运行依赖。切换账号不会转移论文文件、网盘权限或任务上下文。项目版在当前目录使用仓库内的 paper.py，便携版使用随包附带的 .runtime，不依赖用户的电脑路径。

## 本地扩展 · 先拟任务，按图验收

本地 CAP V7 先生成并阅读本图提示词。所有论文图都禁用仅供分区的横线、竖线、短划、单边线、虚线和细条。先把同一组内容放入完整闭合框，已有清楚外框时用留白和对齐。不要把每个标签单独装框。检查组间、列头、卡内、图例、底部说明和自动生成的装饰。保留表示真实数据流、坐标、误差、公式和对象特征的线。若移去线只影响分区，就删去它。原稿有同类问题时也要复核，保护科学信息。

本地 CAP V7 使用当前目录的 paper.py。先看[匿名物件示例](paper-figure-workflow/templates/interior.svg)与[局部科学插画](paper-figure-workflow/references/interior.md)。助手依据本文写 brief.illustration，工作台在去字图检查卡片内图形与并列彩度。短请求由助手补齐 [逐线任务与三个构图备选](paper-figure-workflow/references/anchors.md#先写本图提示词再排线)。新建分层方法图用 brief.flow 逐条登记真实输入、判定、拒绝出口和禁止依赖。references 先生成 task_prompt，study 对照实际线路的端口、页码和可达性。所有语义卡均有厚度，分区底色更浅。study 给出路由检查与 replay.json。换环境重放时用同一原稿、同一版本的输入、字体及工具，在新目录执行 figures study --anchor 锚点文件 --match 旧版复现记录。前后不一致时先检查文件、工具和字体。详见[复绘说明](paper-figure-workflow/references/anchors.md)。

## 本地扩展 · 几何锚点与凸版层次

[完整绘图提示词与复绘说明](paper-figure-workflow/references/anchors.md) · [四份可复用空白布局](paper-figure-workflow/templates/anchors)

`figures anchor` 从现有原生稿提取几何和端口，`figures scaffold` 生成空白布局，`figures study --anchor` 检查改稿是否移动了框或换了线路。新建分层卡片按底面积调节亮度，旧版研究稿保持原设定。此扩展保留原上游版本标识。

## v3.65 多向构思、八维双审与分层插画

每个方法模块先探索不同视觉表达。references 提示同类范式与跨主题关系，visual_plan 记录三种构思的取舍，工作台核对实印框和插画落点。

[方法图设计和评分规范](paper-figure-workflow/references/method-quality.md)新增内部逻辑链路思维框、科研符号和编解码图形规则。工作台检查真实子框连线以及最终缩放后的最大字号。两位读者分别按八个维度评分，每位读者每项最低合格分为 8/10。外部读者可用 figures check-scores 复查，正式签发仍需完整双审。

普通方法图由作者依据论文机制自主构图。采用青玉绿与雾蓝紫印刷色，非证据插画由宿主内置工具从本次匿名描述生成。见[普通工作台](paper-figure-workflow/references/ordinary.md)。

把研究问题落在真实任务和局部操作里。用 thread 将不同框内共同回答一个问题的原生标签联排，逐步读图先在实稿中同时点亮这些依据，再逐条看动作。

在父框内用真实子框端口连接局部状态和操作。阅读预览会跟进局部变换，印刷稿只保留必要用字。见[框内讲解](paper-figure-workflow/references/ordinary.md#框内讲解)。

画布支持按论文数学字体在同一行混排文字与原生公式。模块选词时即可按印刷字号测宽，编辑稿保留公式源码。数学混排需要 LuaLaTeX。

框内的科学图形和可替换插画可分别设计。工作台按模块记录适合生成的外观，把同一篇的素材合并为匿名请求。具备内置生图能力的宿主负责调用、看图和合成。字体、条件、端口、数据和连线始终由矢量层绘制。无生图工具时可查看原生稿。见[分层制作](paper-figure-workflow/references/ordinary.md#同一物件的科学层和插画层)。

本版新增 ACL 字体与实印字号、按机制检索公开原图、同源图例与梯形端口。工作台先读本地论文，再以多种类别和关键关系寻找可借鉴的表达。每个模块独立检索并追踪进出信号，字宽在构思时按原稿测量，局部绘制保持外围端口。离线内置 63 条公开案例观察（含本次整理的 20 篇论文与 31 个 NNTikZ 图例），仅分发观察与来源，另可选择更新 [FigureForge](https://github.com/qwdwqfwq/topconf-paper-figure-gallery) 的公开索引。只有显式 --refresh 才会从该图库下载元数据，普通检索不外传论文。参见[操作说明](paper-figure-workflow/references/ordinary.md)和[会议排版](paper-figure-workflow/references/typography.md)。

## v3.51 从构思到印刷共用一套画法

用 `figures start` 取得原稿版心与印刷色建议。普通框和重点框均为纯白底，重点用实色轮廓与对象变化突出。宏观分组可用暖纸灰。旧版封存稿保留原有颜色。

在蓝图中选定一套油墨，先试画同一物件的两种状态，分配模块、内部小图符和线条的角色。工作台将这份决定同时用于局部草稿、匿名素材委托与最终矢量绘制。小尺寸下可把概念稿的关键特征重绘成可编辑路径。原稿、撤图稿、灰度稿可随时对照。已有论文数据与原始照片不参与换色。

[设计操作](paper-figure-workflow/references/ordinary.md#印刷配色) · [印刷色号和使用边界](paper-figure-workflow/references/color.md)

## v3.50 从依赖画出方法图并签发

普通工作台沿同一份原稿、机制、版心与美术蓝图走到交付。用 `figures issue` 创建单个方法图的回填计划。作者根据研究对象选择构图、局部插画和物件的变化，工作台把依赖变成真实端口间的连线，沿用两级印刷字样和连续框线。两名读者先各自封存匿名读图，再核对原文。修订保留首读和旧稿，明确区分知情复审。最后从批准的版本导出、增量回填并独立审计。

[普通工作台与签发接口](paper-figure-workflow/references/ordinary.md)说明输入及次序。宿主负责安排隔离读者和执行获准的概念生图。普通独立草稿与底层 PDF 命令本身不产生发布回执。

## v3.49 连续边框与重点用色

跨模块连线直接穿过框线，保留交点供放大查看。方法图默认用实色描边突出重点，框内保留纸白。原有的科学色标和作者指定的原色仍可保留。旧画稿可原样重绘，修订时采用新规则。

## v3.48 主体与图标一起试画

读正文时就为难懂的操作及多个角色构思插画。通过 [illustrate](paper-figure-workflow/references/ordinary.md#主体与图标一起试画) 描述匿名外观。普通 study 找到画面中的实际用途，按画风合并小件并返回宿主生图请求。由宿主 Agent 调用内置工具、检查并装配。单独运行 Python 不会发起模型请求。trials.pdf 在同一位置比较原生与插画版本，每类可以独立撤回。没有生图能力时仍可完成原生绘制。

## v3.47 全稿设计与草稿联动

普通调用从原文和真实版心开始，先装配整组原生草稿。工作台按实际绘制位置汇总同一符号的各处用法，并采样框线、文字、端口和数据标记。作者对照整幅校样与 overview.pdf，在 overview.json 定位不同状态和图例，决定哪些位置应当共用设计、哪些关系需要区别。使用 `figures revise --study ID --spec EDIT.json` 直接修改草稿。可用 accent 根据对象身份自动排布共享或增减标记。[操作说明](paper-figure-workflow/references/ordinary.md#全稿设计)

## v3.46 小部件与印刷尺寸

把图符放到读者需要辨认的操作里。普通入口根据形态、实际尺寸和文字留白安排 [可选的单件委托](paper-figure-workflow/references/ordinary.md#小部件的印刷设计)。同一符号可以跨状态复用。宿主无生图工具或图像不适合最终尺寸时，原生标记独立可用。插件提供本地装配与匿名提示，由宿主调用内置工具，不会自行连接第三方。

## v3.44 插画选材与原生小稿

[普通工作台](paper-figure-workflow/references/ordinary.md)从方法正文和图中动作设计原生局部。每个局部自带实际图形、证据和目标位置，可在成图前看去字稿。只有需要非证据外观的对象才交给生图工具。案例专属插画留在案例里。

## v3.43 局部设计和数据比较

在普通工作台里按论文设计可复用的矢量图符和边框，图例直接使用同一原件。数值区间、端点、刻度和参考线共用数据比例尺。study 和 paint 同时输出可离线筛选的 `*.details.html`，按实例放大看线端、边框、微型图标和刻度，也可切换灰度。用法见[普通制图入口](paper-figure-workflow/references/ordinary.md)。局部预览供作者改稿，独立读者仍只收到匿名图。

## v3.42 模块边界与读图顺序

在普通工作台里，线框根据内部操作自动包围，连线直接使用框的边界。图例和信号共用笔触。选择一张校样时，打开 `*.walk.html` 用方向键按实际路径看每一步。图中不插入操作说明，逐步提示只给作者。

每个插画部件和重复对象先决定用途、造型和精确层分工。支持 `figures direct --part`、宿主内置生图、目检和 `figures mount --part` 单件替换。多个实例可共用底稿，各自的身份、数量和状态由原生图层控制。命令行本身不调用远端模型。

`figures start` 测量原稿，study 与 paint 生成栏宽与实印字号对照。具有排版授权时，`figures fit` 从源稿副本生成空位试排，可比较单栏、跨栏及图文顺序。编译后再用 `figures fit --compiled` 对照实际图文位置。正式回填前独立双审不变。详见[普通工作台](paper-figure-workflow/references/ordinary.md)。

## v3.41 科研、审稿、艺术和文字

`figures study` 与 `figures paint` 同时生成 editorial.json。科研员把论文证据绑定到实际图元和线路。审稿人能双向追踪声明过的机制，独立双审另行在匿名图上发现遗漏。艺术设计可按身份连接前后状态的物件。文本审核按实际字体度量选择等义短标。参见[普通工作台](paper-figure-workflow/references/ordinary.md)。

修改局部时从 review 给出的 edit.json 开始，用 `python3 paper.py figures revise --desk new-study --spec new-reading/edit.json` 继承原稿素材、底层和构图。审稿意见和证据原句只供内部核对，不自动印到图中。

## v3.40 普通插图工作台

按 [作者指南](paper-figure-workflow/references/ordinary.md) 在 start 与 study 之间执行 figures direct。它在本地绘制对象稿，按需生成供宿主使用的匿名插画委托。作者在宿主中直接使用内置 image_gen，检查结果后通过 figures mount --desk DIR --image FILE 导入本次素材，再将 art 和几何图元在同一坐标系中组合。宿主没有授权工具时保留矢量路线并说明限制。不得把实验图片、定量信息或科学关系交给图像模型。

工作台支持以物件为局部坐标系，在同一物件下方绘制 under、以 actor 放入素材、在上方叠加 marks。layout 支持任意横纵嵌套、不同尺寸和连线随局部移动。先用 study 比较实际效果，再执行 figures paint --desk DIR --study ID 保留所选构图。

需跨机复绘时保存方向文件、原始素材与分层源稿。art 目录包含原图、分离素材与取色记录。嵌图 SVG 可离线使用，.vector.png 提供独立的无插画校样。生图调用次数与作者、读者用量分开记录，无法得到的图像用量保持未知。


在宿主中调用 paper-figure-workflow 即可阅读论文和设计一组图。作者在[普通工作台](paper-figure-workflow/references/ordinary.md)选择能讲清原理的对象、构图、色彩和字体。可以让同一个对象在草图及精绘中保持身份。通过印刷宽度比较、去字稿与灰度预览判断画面。没有指定风格或特定绘图主题。请安装完整版本，在新的会话中确认实际技能路径和工作台版本。

```sh
python3 paper.py figures start --source paper.pdf --out new-study
```

该命令在本地建立工作台。创作由当前宿主完成。已允许 Codex 读取稿件和独立审图时，可以运行下例。两张图一起审，同一轮无需为每张再开作者。两位读者互相隔离，先看匿名图片，再各自读论文提出核对项。长文按需添加 --pages 选出正文、例外、数据与依据所在页。此操作会向 Codex 提交指定论文文字和图稿并产生用量。其他宿主使用各自的独立读者。

```sh
python3 paper.py figures direct --desk new-study --spec direction.json
# 需要非证据插画时，宿主调用原生生图工具并查看原图后执行 figures mount
python3 paper.py figures study --desk new-study --spec studies.json
# 检查预览和局部，在 studies.json 含 layout 时使用 study 返回的编号
python3 paper.py figures paint --desk new-study --study STUDY_ID
# 将 ID 替换为 paint 返回的 edition，仅在获准调用 Codex 双审时执行
python3 paper.py figures review --source paper.pdf --desk new-study --edition ID --out new-reading --codex-readers
```

查看 review.json 中的 draft_decision、读者原始复述和 costs.json。费用文件只含这次独立审读的用量，作者与外部协调另计。独立图稿始终未签发。原位回填仍遵守完整的生产和保真流程。

工作台提供两种可独立组合的操作。作者可以用自己的矢量造型反复表现一个对象的状态，也可以把实测量切成可定位的片段，对同一批观察的等量片段画守恒曲带。色彩、坐标、分组、对象和构图由作者根据论文决定。

如需返修，review 只向上层返回决定和文件位置。交给全新作者上下文的材料为原稿、START.md、选中稿的 studies.json 与 plates.json、编号预览和 redesign.md。直接使用同一工作台目录，无需转发历史消息或读者日志。保存原稿和之前的 edition。仅在宿主确实会启动两位独立读者时，向制图进程显式传入 PAPER_FIGURE_EXTERNAL_REVIEW=1，此时作者只交接编号。这个变量不会启动读者。默认由宿主在授权后实际调用 review。工作台无法限制宿主在插件外单独绘图，外部图不能获得此入口的审阅记录。

工作台随原稿提取可用的线框色相，在纸面、主干、重点和数据身份之间分配颜色。颜色不足时标明后备来源。单墨、双墨或灰阶的框线设计可在同一份图稿上比较，量值与科学色标独立保留。详见[印刷配色](paper-figure-workflow/references/color.md)。

## 直接修改图中的线和字

本地扩展默认附带 PowerPoint 文件。新制或修订的整体布局在 study 生成可编辑校样，在 paint 生成按图号命名的 PPTX、SVG、PDF 和 PNG。全部语义卡的纸边、正面、亮线分别可调。跨卡连接线保留原生线端，移动卡片后请核对线端。可在[制作说明](paper-figure-workflow/references/editable-figures.md)查看自动提示词、兼容性和旧图转换办法。论文纸面尺寸仍以 PDF 为准。

## 第一次安装

以下命令安装 v3.65.0。插件内部版本号为 `3.65.0-harness`。

适用于能读写本地文件和执行命令的 Agent。推荐 Python 3.12、Git 和一份只含发行代码的目录。以下为 macOS / Linux 终端命令。可以直接下载上方标签的完整源码包，解压后从第二步开始。请勿只下载 SKILL.md。

### 1. 获取固定版本

```sh
git clone --branch v3.65.0 --depth 1 https://github.com/blackvccat/agent_for_paper.git agent-for-paper-v3650
cd agent-for-paper-v3650
```

解压 ZIP 时请保留隐藏目录和 UTF-8 文件名。若系统解压工具提示字符编码错误，请在新目录运行 `python3 -m zipfile -e agent_for_paper-3.65.0.zip ./unpacked`，按实际文件名替换，进入含 `paper.py` 和 `入口核验.json` 的目录。

### 2. 检查文件并创建独立环境

```sh
python3 paper.py verify
python3 paper.py setup
python3 paper.py doctor --summary
```

确认版本为 `3.65.0-harness`，状态为 `pass`。首次 setup 通过 pip 下载依赖，在用户目录创建独立环境，不需要 sudo，也不修改系统 Python。以后在同一账户下用 `python3 paper.py`，不必激活环境。离线可使用 `python3 paper.py setup --wheelhouse /path/to/wheels`，目录要包含当前系统、架构和 Python 版本的全部依赖包。已有兼容环境可以跳过 setup，设置 `PAPER_FIGURE_PYTHON` 指向解释器的绝对路径。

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
gemini extensions install https://github.com/blackvccat/agent_for_paper --ref v3.65.0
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
# 开发者在完整源码目录另运行 python3 paper.py self-test --summary --require-all --log acceptance.log
python3 "$PLUGIN/paper.py" smoke-test --out-dir demo
```

<details>
<summary>历史版本与兼容实验（仅在明确需要旧版设计试验时使用）</summary>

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

</details>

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
