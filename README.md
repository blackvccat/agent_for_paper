# Agent for Paper 🐱🐱🐱

**科研配图与 PDF 原位补图工作流 · `v3.7.0-harness`**　[发布说明](CHANGELOG.md) · [工作流规则](paper-figure-workflow/SKILL.md) · [模块清单](module.json)

给定论文 PDF、可追溯的科学依据和一份描述图形的 JSON 场景，工作流可以匹配原稿字体和配色，生成矢量图，并把经过独立审阅的图放进原有空白图槽。也可只生成独立图和可编辑源文件。

| 需求 | 从这里开始 |
| --- | --- |
| 在新环境验证安装 | [安装与自测](#安装与自测) |
| 让标题、标签和数学式接近论文原稿 | [科研排版](paper-figure-workflow/references/typography.md) |
| 区分重点模块、数据系列和连续数值 | [配色规范](paper-figure-workflow/references/color.md) |
| 生成图并准备回填 | [从场景到审阅稿](#从场景到审阅稿) |
| 接入 Agent、核对独立审阅要求 | [AGENTS.md](AGENTS.md) · [审阅契约](paper-figure-workflow/references/review_contracts.md) |

## 安装与自测

已登录 GitHub CLI 时可用

```sh
gh repo clone blackvccat/agent_for_paper
```

使用已配置的 SSH 密钥也可直接克隆指定版本

```sh
git clone --branch v3.7.0 git@github.com:blackvccat/agent_for_paper.git
```

选择一种克隆方式后，在 macOS 或 Linux 终端执行以下命令。建议使用 Python 3.12。模块支持 Python 3.9 起的兼容解释器，安装前请确认依赖有对应平台的发行包。

```sh
cd agent_for_paper
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python harness/cli.py --version
python harness/cli.py doctor --json
python harness/cli.py self-test
```

[requirements.txt](requirements.txt) 固定完整测试和演示稿导出所需的直接 Python 依赖。运行环境规格见 [runtime-lock.json](runtime-lock.json)。`doctor` 会核对模块版本和 [文件校验清单](入口核验.json)，并检测外部程序。自测使用合成数据和临时文件。

**正式公式排版还需要 TeX Live**，请安装 LuaLaTeX、amsmath、fontspec、unicode-math 和 luaotfload。安装后用 `lualatex --version` 和 `kpsewhich unicode-math.sty` 检查环境。可用 `PAPER_FIGURE_LUALATEX` 指向可执行文件。缺少 LuaLaTeX 时，自测会跳过对应的真实编译测试，正式排版命令会报错。草稿可在 `match-style` 中显式指定 `--engine mathtext`。

仓库随附 19 个 OpenType 文件。字体来源和指纹在 [fonts/manifest.json](fonts/manifest.json)，许可和上游说明随各字体目录提供。字体以西文和数学为主，扫描页、未知字体和中文混排需人工核对。

## 从场景到审阅稿

先把论文副本放在 `runs/demo/original.pdf`。依据正文、图注和可信数据准备 `runs/demo/layout.json`，可参考 [场景模板](paper-figure-workflow/templates/scene.template.json)。CLI 需要明确的图元、几何布局和科学语义。自动取色不会替作者决定论文的创新点，也不会补造缺失的实验数据。

```sh
D=runs/demo
python harness/cli.py survey --source "$D/original.pdf" --out-dir "$D/survey"
python harness/cli.py match-style --source "$D/original.pdf" --scene "$D/layout.json" --out "$D/typed.json"
python harness/cli.py match-color --source "$D/original.pdf" --scene "$D/typed.json" --out "$D/final.json" --summary
python harness/cli.py measure-text --scene "$D/final.json" --summary
python harness/cli.py render-scene --scene "$D/final.json" --out-dir "$D" --export-pptx --summary
```

保留场景之间的相对路径。`match-style` 和 `match-color` 拒绝覆盖既有输出，迭代时请换新文件名。`--summary` 只缩短终端返回，完整诊断仍在文件中。快速试排可用 `render-scene --fast`，正式审阅前要恢复完整渲染。

- **排版**　独立判断正文和数学字体，支持五种配置。PDF 和 SVG 中的科研字形转为矢量轮廓。修改公式请编辑场景里的 LaTeX 重新渲染。PPTX 保留普通文字框，数学公式为矢量形状，播放设备需要安装所选字体。
- **配色**　架构图通过 `color_intent.roles` 指定需要强调的对象。分类图使用稳定的 `series_id`。连续图声明真实的数值域，发散图还需注明中点。颜色依据不足时默认采用灰度。审阅 `color_profile.json` 和实际成图，避免仅靠色相传递信息。
- **成图**　主要文件为 `figure.pdf`、`figure.svg`、300 DPI 的 `figure.png` 和可选的 `figure.pptx`。还会生成几何报告、SVG 校验、调试叠图及局部特写。科学图可保留显式声明的位图素材。

## 独立审阅与原位回填

正式任务从 [计划模板](paper-figure-workflow/templates/plan.template.json) 开始，按 [SKILL.md](paper-figure-workflow/SKILL.md) 锁定原稿、图槽和证据范围。默认 `fast` 流程保留独立机制复核、科学盲读和视觉几何审阅。CLI 负责校验输入、文件身份和证据覆盖，审稿人负责检查科学含义与真实尺寸下的可读性。

1. 勘测空白区域，核对图注和上下文。没有可证实的空白槽位时停止该图的原位回填。
2. 核对机制与蓝图，再制图。检查全图、灰度样张、连线两端、交叉和图例。双审通过后用 `package-deliverables` 打包。
3. 用 `patch-pdf` 从原始论文增量生成新 PDF。独立运行 `audit-preservation` 核对字形、版式、链接与元数据、原有对象和内容流、144/300 DPI 图槽外像素及实际落位。通过后签发交付记录。

## 本地文件与隐私

建议把论文、素材、场景和交付结果统一放在 `runs/`。运行计划和公式缓存位于 `.workflow/`。这些目录以及本地虚拟环境、试验目录和常见渲染文件由 Git 忽略。交付包可能包含原稿证据副本，分享前请逐项核对。仓库中的测试源码只使用通用样例，不需要任何实际论文。
