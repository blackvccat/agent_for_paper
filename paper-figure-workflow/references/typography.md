# 科研排版接口 · v3.6

## 运行

在模块根目录用同一 Python 环境启动。项目内置的 TeX Live 运行目录只对本机有效。其他机器请安装 TeX Live，确保 LuaLaTeX、amsmath、fontspec 与 unicode-math 可用，另需 Python 的 fontTools、PyMuPDF、Matplotlib 与 Pillow。演示稿需要 python-pptx。优先读取环境变量 PAPER_FIGURE_LUALATEX，然后查找项目 .workflow/texlive/bin 下的专用运行时，最后查找 PATH。运行时不下载字体。doctor 提供被动发现，实际编译用 measure-text。

```sh
python3 harness/cli.py match-style --source original.pdf --out style.json
python3 harness/cli.py match-style --source original.pdf --scene layout.json --out final.json --engine lualatex
python3 harness/cli.py measure-text --scene final.json --summary
python3 harness/cli.py render-scene --scene final.json --out-dir final --export-pptx --summary
```

场景输出使用同目录的新文件名，保留相对引用。草稿显式加 `--engine mathtext`，快速排版迭代可用 `render-scene --fast`。该开关只跳过部分导出，不更换数学引擎。正式会签前取消 --fast 并核对 geometry_audit.json 中的 typography、字号和所有碰撞。--summary 只缩短终端输出，诊断失败请看完整文件。测量指令省略 --summary 可查看每个公式的详情。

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

数学对象写单个 latex 字段，使用单行数学内容。支持分式、根式、矩阵、部分多行环境及常用命令，允许集合见 [实现](../../harness/scientific_typesetting.py)。不接受外部文件、用户宏、任意文档或脚本。启用固定模板、受限命令、独立临时目录、禁用 shell escape、设置编译时限。只处理可信工作区的排版输入。批量排版按公式、字号、字库、引擎及实现身份缓存，外部未锁定 TeX 使用独立编译。缓存仅存字形轮廓和位置，应视同论文内容保护，可由 PAPER_FIGURE_MATH_CACHE 指定。正式编译失败时停止，不自动降级。当前项目缓存记录中 hits/misses 和 batches 分别表示复用数、编译的唯一式子数和批次。

PDF、SVG 中科学字体按真实字形转为轮廓，避免阅读端替换字体，图内标签因此无法当作普通 PDF 文字搜索。保留 Scene 供修改。通过 render-scene --export-pptx 生成的演示稿保留普通文字框，公式是可缩放路径。PPTX 不嵌入字体，在其他电脑上请安装所选文字字体。单独从已转曲 SVG 执行 export-pptx 只会得到形状。未绑定 typography 的旧场景保留旧引擎。
