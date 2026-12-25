# 论文原位补图模块入口

- 用户用中文或英文提出论文配图、改图、图表审阅、版面调整等请求时，主动采用本地版本。若前文明确是配图工作，“继续画”“图 2 再改一版”“换成单栏”等也按同一任务处理。用户无需提供专用命令、长提示词或阶段确认。
- 先完整读取 [唯一工作流规则](paper-figure-workflow/SKILL.md)，按其中的短请求规则自动拟定任务并执行。仅询问原理、评估可行性、修改工作流本身或仅索要提示词时，不要启动绘图或回填。
- 查看 [模块清单](module.json)，确认输入、工具、硬阻塞和交付契约。使用本文件所在目录的 `paper.py`，以本地版本为准，不委托同名缓存副本。
- 用 [Harness CLI](harness/cli.py) 执行本地确定性操作。运行 `python3 harness/cli.py --help` 查看命令。

- CAP V6 先看[卡内示例](paper-figure-workflow/templates/interior.svg)和[局部作图与复核](paper-figure-workflow/references/interior.md)。助手自动按本稿填 brief.illustration。检查去字稿的对象、变化、去向与 study 的 interior 提示。分层方法图从论文独立拟定三种构图和 brief.flow，执行 references 生成本图提示词后才排图。先按实际依赖走通路径，再对齐端口。所有语义卡都有短纸边和亮线。检查 study 的 routing、禁行路径、实印灰度与去字小稿。保留可编辑 PPTX。只读或限定格式依用户意图执行。
