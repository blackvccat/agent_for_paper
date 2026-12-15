# 先读方法，再决定怎样画

3.21 新稿须先执行[自主叙事和匿名复述](narrative.md)。先封存图内理解，再查看作者归纳或正文。重绘由 read_trace 的 recall 参数记录，旧版回查按原来的契约。

新稿同步执行[读图与分支复述](flow.md)。先依据论文区分方法、混合和纯比较图。重绘读者在 brief 前记录 read_trace，复核原文后提交逐支解读。

这是新方法图的默认路线。由 Agent 读原文、提出问题、设计画面。命令行负责定位、核查和渲染。运行命令本身不会调用大模型，单独给程序一个 PDF 无法得到已经理解和核验的图稿。

## 读取

先用勘测结果或 PDF 目录定位相关图、方法、目标函数与必要附录。图注用于确定范围。图注缺少条件、变换、任务分工或训练与推理差异时，继续读正文及所指章节。跨页段落要读到结尾。仅当正文也无法支撑时才记录证据缺口。遇到图像型 PDF、公式字符错乱或多栏顺序含混时，对照原页可见内容。

```sh
python3 -B harness/cli.py read-method --source paper.pdf --pages 2-5 --out reading.json
python3 -B harness/cli.py read-method --source paper.pdf --pages 2-5 --blocks p2b4,p3b7
```

第一条返回各块开头，第二条按需读全文。以上编号仅示意，页码从 1 开始。用同一阅读索引覆盖引用段落。可在本地读取已保存的 reading.json，避免重复传入整篇论文。OCR 必须独立核对，缺证据不得自行补句。

## 由 Agent 提案

1. 先用原文回答一个读者问题。说明各阶段谁能看到什么、变换发生在何处、学习信号来自哪里、结果用于什么。对照一个容易画错的条件，例如改变顺序后哪些量会不同。不要从词频、模型名或既有图的形状推出机制。
2. 按[发散与收敛](divergence.md)比较 6–10 条叙述，绘制并独立盲读 3–4 张小稿，具体说明读者首先看什么，用什么空间关系辨别关键差异，哪里容易误解。只精绘入选稿。不要求分栏、箭头数量、固定版式、公式或某类图元。先独立设计，再视需要查图库。若关键信息只有照片、测量或实验数据才能支撑，沿用素材门禁。
3. 针对当前问题编写原生矢量源，给能指出事实的图元分组命名。建议保留可编辑文本和字体，提交不依赖外部字体的轮廓稿。示例直接标出示意性质。每条条件都要有原文与图上位置可供质疑和复读。

新方法稿的普通标签按[排版规范](typography.md)用同一字族直接落在对象旁。下例的 WIDTH_PT 取自最终可用宽度，不能填原始画布像素。检查最终交付页的页首、页脚、边注、图间空隙和 HTML，删除重复说明。历史 --legacy-study 仅供回查。

### story.json 字段

- 先备 evidence.json，用 select-method 生成 version 2 及选案字段。旧稿仅供 --legacy-study 历史查看。source_sha256 取自阅读索引。question、answer、scope、language、omissions 记录问题、答案、范围、图内语言和省略项。
- alternatives 每项有 id、entry、visual_relation、risk。selected 是入选项 ID，selection_reason 写可核验的取舍。无需从预设载体中选名。
- evidence 每项有 id、block、quote、section、role。role 取 body 或 caption。quote 是按阅读索引规范化的短引文。每条主张要有正文依据，全图至少两块不同正文。只有一个块时先核对相邻解释、定义或附录，无第二处依据可保留未签收草稿。
- claims 每项有 id、subject、change、condition、cannot_infer、evidence 和 ink_ids。后两项分别引用证据 ID 列表与静态 SVG 中相应组或图元 ID 列表。位置、颜色和箭头的真实含义须独立检查。

```sh
python3 -B harness/cli.py letter-method --source paper.pdf --svg source.svg --width-pt "$WIDTH_PT" --out-dir typeset
python3 -B harness/cli.py compose-method --source paper.pdf --reading reading.json --story story.json --svg typeset/method.svg --lettering typeset/lettering.json --out-dir proof --summary
```

默认用 MuPDF。虚线、特殊字形等可用 --backend chrome，核查成品与原始 SVG。命令会检查原文身份、逐块引文、正文覆盖和图元引用，再输出 PDF、彩色和灰度图及 report.json。程序无法判断引文是否蕴含某个结论、图元是否完全可见或含义是否正确。输出仅供审阅。

## 接入正式蓝图

原有机制独立防漏、图例、素材、场景和连线验收继续生效。用比较板上全部入围项的 ID 并沿用主稿 selected，填写 explanation.candidates 的完整机制分组，保留每条依赖与路径。用 explanation.agent_story 关联上述设计，source、reading、story、svg、report 各是相对蓝图的 path 与 sha256。realization 按 claim ID 索引，每项给出 node_id 及对应 scene_ids 列表。检查会重放引文、图元和实物身份，确认每条主张都有场景落点。此路线无需运行旧版画法选择器。历史候选若另带 search_sha256，原 layout_choice 仍需核验。

科学审查和视觉审查先独立看无提示图，再分头核对证据。每次只传当前图、必要章节和变更范围。不能将构图研究的结论直接用于原位回填，也不能把输出字节数当作实际 token。


研究稿和正式场景都检查标题周围的解释性小字，优先合并为一个明确主标签。绑定脚本所需文件必须列入已审核步骤输出。
