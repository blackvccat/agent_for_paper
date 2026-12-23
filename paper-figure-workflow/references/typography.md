# 科研排版与图中文字

## 运行

在模块根目录用同一 Python 环境启动。项目内置的 TeX Live 运行目录只对本机有效。其他机器请安装 TeX Live，确保 LuaLaTeX、amsmath、fontspec 与 unicode-math 可用，另需 Python 的 fontTools、PyMuPDF、Matplotlib 与 Pillow。演示稿需要 python-pptx。优先读取环境变量 PAPER_FIGURE_LUALATEX，然后查找项目 .workflow/texlive/bin 下的专用运行时，最后查找 PATH。运行时不下载字体。doctor 提供被动发现，实际编译用 measure-text。

```sh
python3 harness/cli.py match-style --source original.pdf --out style.json
python3 harness/cli.py match-style --source original.pdf --scene layout.json --out final.json --engine lualatex
python3 harness/cli.py measure-text --scene final.json --summary
python3 harness/cli.py render-scene --scene final.json --out-dir final --export-pptx --summary
```

场景输出使用同目录的新文件名，保留相对引用。需要同时绑定配色时，先 `match-style`，再用同一原稿执行 `match-color`，后续测量和渲染使用配色后的场景。配色冻结后若换字体，从冻结前的布局重做这两步。草稿显式加 `--engine mathtext`，快速排版迭代可用 `render-scene --fast`。该开关只跳过部分导出，不更换数学引擎。正式会签前取消 --fast 并核对 geometry_audit.json 中的 typography、字号和所有碰撞。省略 `--summary` 可查看文字换行、行块尺寸、公式和最小字形详情。

## ACL 会议排版

`figures start` 和 `match-style` 接受 --venue auto、acl、generic。自动识别匿名投稿抬头和 ACL 年会论文集页眉。用户明确指定时优先使用其目标。依据 [ACLPUB](https://acl-org.github.io/ACLPUB/formatting.html)，西文以 Times Roman 为先，可用 Times New Roman 或 Computer Modern Roman。本工作流按用户偏好让图内正文和标题均小于论文正文。图例、文字、数字、刻度和公式基准共用一档，保留论文原图注字号。实印字号必须严格小于原文正文，任何外部指定值均须满足。见[方法图逐项验收](method-quality.md)。会议未规定 Encoder 的几何形状。

工作台优先用本机成对的 Times New Roman 正粗体，记录字体摘要，不打包系统字库。原稿为 Computer Modern 时采用 Latin Modern Roman。缺 Times 时退到 TeX Gyre Termes。两种替代字族均在 text_basis 中明示，不能据此声称通过官方合规核验。图内文字可编辑 SVG 保留字族，出版 PDF 以轮廓保形。整篇论文仍要另查字体嵌入和最终栏宽。

## 自动匹配与人工覆盖

按原 PDF 可提取的可见文字量加权，分开统计非粗体正文与疑似数学字族。记录来源指纹、主要字族、常见正文字号和回退标记。正文选标题与标签，数学字族独立决定数学字体。默认不覆写布局中明确的字号和宽度。标题用 font_role 设置为 title，说明用 label。已有衬线标签或至少 10 pt 的粗体默认作为标题。设定 --profile 可固定如下组合。

| 配置 | 标题 | 标签 | 数学 |
|---|---|---|---|
| times | TeX Gyre Termes | TeX Gyre Heros | STIX Two Math |
| modern | Latin Modern Roman | Latin Modern Sans | Latin Modern Math |
| stix | STIX Two Text | Source Sans 3 | STIX Two Math |
| libertinus | Libertinus Serif | Libertinus Sans | Libertinus Math |
| sans | Source Sans 3 | Source Sans 3 | STIX Two Math |

字库与源站记录在 [manifest](../../fonts/manifest.json)，按原版文件分发，许可随各字族保存。自动识别使用字族名称启发式匹配，扫描件、混排和未知字体应人工核对。无足够证据时 fallback 或 math_inferred_from_body 会被标记。字库主要覆盖西文，未提供汉字全覆盖与复杂文字塑形。缺字会报错。标签按字形前进宽度排布，不进行整段复杂塑形。确认个人字体环境和出版要求后再用于其他稿件。

## 数学与导出边界

数学对象写单个 `latex` 字段，使用单行数学内容。支持分式、根式、矩阵、部分多行环境及常用命令，允许集合见 [实现](../../harness/scientific_typesetting.py)。不接受外部文件、用户宏、任意文档或脚本。使用固定模板和独立临时目录，禁用 shell escape，设置编译时限。只处理可信工作区的输入。渲染前检查字库清单和来源指纹格式，按场景保存的字族证据与人工选择重算配置；原稿是否对应实际任务仍由计划和审阅核实。公式中的 `\mathbf` 和 `\textbf` 使用项目标题字族的粗体文件。LuaLaTeX 报缺字或字体形状被替换时，即使进程返回成功也停止。需要数学粗体变量时可按原稿使用 `\symbf`，核对实际正斜体。正式编译失败时不切换到草稿引擎。

### 核实公式复用

把 `PAPER_FIGURE_MATH_CACHE` 设为本轮受信任的私有目录，测量和渲染使用相同设置。默认目录为 `.workflow/formula-cache`。记录含字形轮廓、位置、字符和本机依赖路径，应视同论文内容保护。校验和可发现损坏与错放，不能抵御有人同时改写缓存与校验和。该目录不随可编辑源发布。

LuaLaTeX 按去重后的公式与字号批量编译。复用条件包括实现、引擎、同目录的 `kpsewhich`、主要搜索环境、PyMuPDF 和字体文件身份。首次编译使用 `--recorder` 收集实际输入。每次复用时在独立临时目录重新查询包、格式、Lua 模块等文件路径，并重新散列记录中的输入，包括 Lua 字体缓存。相同依赖清单只查一次。指定外部 TeX 也执行相同检查。若找不到配套的 `kpsewhich`、依赖记录不全或解析结果无法核实，仍可编译，不保留该批的复用记录。可执行文件和 TeX 安装需来自受信任的本机环境。

查看 `geometry_audit.json` 中的 `typography.formula_cache` 或测量摘要中的 `cache`。其中 `unique` 表示唯一公式和字号组合数，`hits` 表示复用数，`misses` 表示本轮编译数，`batches` 表示启动 LuaLaTeX 的批次数。缓存损坏或依赖改变会重新编译相关项。检查 `cache_status` 可区分依赖已核实的 `verified`、本轮无法核实依赖的 `unverified_dependencies`、已编译但不能写入缓存的 `write_failed`。其中 `verified` 也可能是首次编译，判断是否复用应看 `hits`。

PDF、SVG 中科学字体按真实字形转为轮廓，避免阅读端替换字体，图内标签因此无法当作普通 PDF 文字搜索。保留 Scene 供修改。通过 render-scene --export-pptx 生成的演示稿保留普通文字框，公式是可缩放路径。PPTX 不嵌入字体，在其他电脑上请安装所选文字字体。单独从已转曲 SVG 执行 export-pptx 只会得到形状。未绑定 typography 的旧场景保留旧引擎。

## 原生方法稿的标签

优先参考目标期刊的明示规则，其次看原论文中同类图的标签，最后看正文匹配结果。字族差异本身不构成风格优劣。统一一个主要字族和一个常用字号，只给面板编号、必要数学下标等明确角色另设层级。让对应关系、直接标注及真实图例解释读图方式。图内直接标对象和动作，保留图例、单位、时间关系与必要条件。标题下的小字复述、整句边注、重复底栏优先移除。新图必须能独立读出必要条件。不主动加解释段或另附长图注。已有论文图注受原稿保护。切勿把必要说明移成更小的字。

对于简单的横排短标签，用匹配到的已核验科学字体输出两份 SVG。source.svg 需有 viewBox 和可编辑 text，标签 id 以 label- 开头，x、y 为画布中的数值坐标，text-anchor 为 start、middle 或 end。保持直接定位，单行原文，使用可见十六进制纯色，不继承变换和样式。函数核对真实字形包围框，越界、缺字、文字之间碰撞必须改布局。普通标签会统一排版，不能借此排长段、模拟公式或缩小脚注。公式走上述 LuaLaTeX 路线。复杂文字、旋转轴标、原始界面或仅含真实数据的图沿用相应原生工具并保留等效的尺寸复核。

```sh
python3 -B harness/cli.py letter-method --source paper.pdf --svg source.svg --width-pt "$WIDTH_PT" --out-dir typeset
```

WIDTH_PT 为计划放入论文的真实宽度，宽高同时受限时先按更紧的边计算，缩放后再查。按 figure_sizes 从实测正文推导图内两档字号。默认下限取图内普通文字字号。正文 11 pt 时普通文字为 8.5 pt，结构标题为 9.5 pt。字号检测为空时仅按 10 pt 假定正文试排，终审前必须补实测。数值是项目起点，不能当成会议统一标准。用 --minimum-pt 和 --label-pt 按场合覆盖。默认使用匹配的 label 字族。若原图采用衬线字，可选 --family title 取对应正文字族的常规字重。两者均保留精确轮廓，不混搭标题。底图和连线与文字的间距仍需实际观察。空间吃紧时先把能看见的变化画出来，再去重、重排或拆出有明确指向的局部详图，禁止靠缩小字体过关。

editable.svg 保留活字，method.svg 保存真实字形轮廓。compose-method 传 --lettering typeset/lettering.json 和 --svg typeset/method.svg，会重排并校验来源、字号、字库及实物。交付宽度变化后重做。长句与重复短语仅标位置，由作者与独立审阅者按语义取舍。中文等无空格文字不能按英文词数推断信息量。省略 --lettering 时，compose-method 会读取 method.svg 同目录下的 lettering.json。沿用草图比较章节的命令前先排普通标签，并将三件产物放在一起。不得借历史参数跳过新稿检查。


在成品物理尺寸下检查每个标题的相邻文字层。不要叠放小号解释，即使只有一两个词。保留必要对象、条件、数据、单位、公式和图例。用版面关系表达含义，无法删去的关键操作并入同级主标签。


## 科学与审美

原生 letter-method 可使用 --hierarchy，studio 默认启用。label-display-* 使用原稿匹配的粗体标题族，label-key-* 使用原级粗体标签。普通 label-* 沿用实宽基础字号。只提升重点，不能以缩小正文或添加解释行换取空间。轮廓、字体哈希、原文、字号与边界强制复验。
