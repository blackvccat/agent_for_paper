# Agent for Paper 🐱🐱🐱

**科研配图与 PDF 原位补图工作流 · `v3.14.1-harness`**　[发布说明](CHANGELOG.md) · [工作流规则](paper-figure-workflow/SKILL.md) · [模块清单](module.json)

给定论文 PDF、可追溯的科学依据和一份描述图形的 JSON 场景，工作流可以匹配原稿字体和配色，生成矢量图，并把经过独立审阅的图放进原有空白图槽。也可只生成独立图和可编辑源文件。

| 需求 | 从这里开始 |
| --- | --- |
| 在新环境验证安装 | [安装与自测](#安装与自测) |
| 让标题、标签和数学式接近论文原稿 | [科研排版](paper-figure-workflow/references/typography.md) |
| 区分重点模块、数据系列和连续数值 | [配色规范](paper-figure-workflow/references/color.md) |
| 生成图并准备回填 | [从场景到审阅稿](#从场景到审阅稿) |
| 接入 Agent、核对独立审阅要求 | [AGENTS.md](AGENTS.md) · [审阅契约](paper-figure-workflow/references/review_contracts.md) |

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

## 安装与自测

已登录 GitHub CLI 时可用

```sh
gh repo clone blackvccat/agent_for_paper
```

使用 SSH 密钥也可克隆仓库。以下测试请在包含本版代码的目录中执行

```sh
git clone git@github.com:blackvccat/agent_for_paper.git
```

选择一种克隆方式后，在 macOS 或 Linux 终端执行以下命令。建议使用 Python 3.12。模块支持 Python 3.9 起的兼容解释器，安装前请确认依赖有对应平台的发行包。

```sh
cd agent_for_paper
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python harness/cli.py --version
python harness/cli.py doctor --summary
python harness/cli.py self-test --summary
```

[requirements.txt](requirements.txt) 固定完整测试和演示稿导出所需的直接 Python 依赖。运行环境规格见 [runtime-lock.json](runtime-lock.json)。`doctor` 会核对模块版本和 [文件校验清单](入口核验.json)，并检测外部程序。自测使用合成数据和临时文件。

**正式公式排版还需要 TeX Live**，请安装 LuaLaTeX、amsmath、fontspec、unicode-math 和 luaotfload。安装后用 `lualatex --version` 和 `kpsewhich unicode-math.sty` 检查环境。可用 `PAPER_FIGURE_LUALATEX` 指向可执行文件。缺少 LuaLaTeX 时，自测会跳过对应的真实编译测试，正式排版命令会报错。草稿可在 `match-style` 中显式指定 `--engine mathtext`。

仓库随附 19 个 OpenType 文件。字体来源和指纹在 [fonts/manifest.json](fonts/manifest.json)，许可和上游说明随各字体目录提供。字体以西文和数学为主，扫描页、未知字体和中文混排需人工核对。

## 安装验收与演示

安装好 TeX 和 Python 依赖后，可用两条命令验收。日志和演示目录需使用新路径。

```sh
python harness/cli.py self-test --require-all --summary --log runs/acceptance.log
python harness/cli.py smoke-test --out-dir runs/installation
```

第一条命令按测试组统计结果，跳过、空套件或失败都会返回非零退出码。第二条命令生成两页合成稿，实际执行图注定位、排版、配色、连线、公式编译、四种格式导出、增量补图与六项保真审计。打开 `runs/installation/patched.pdf` 看结果，核对 `audit/preservation.json`。可以用 `layout.json`、`typed.json` 和 `scene.json` 了解每一步的数据格式。演示任务不签发独立审稿结论。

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

## 本地文件与隐私

建议把论文、素材、场景和交付结果统一放在 `runs/`。运行计划和公式缓存位于 `.workflow/`。这些目录以及本地虚拟环境、试验目录和常见渲染文件由 Git 忽略。交付包可能包含原稿证据副本，分享前请逐项核对。仓库中的测试源码只使用通用样例，不需要任何实际论文。
