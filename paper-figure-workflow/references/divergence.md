# 从读者问题到选案

新画的方法总览、机理图和方法对照默认走本流程。复刻、原始数据、纯数学推导按各自证据处理。至多两个节点且版式受限时，在蓝图写 constraint 说明依据。不得为了凑数虚构科学分支或缺失的实验结果。

## 先读，再画

1. 按[方法阅读](method-reading.md)取得原文证据，复用已核验的主张 ID。写出一个读者最容易答错的问题和可观察的判据。先别看旧图的列数和配色。想象遮住标签后，读者能凭对象的哪些变化和不变处重建关系。只画原文支持的条件和因果。
2. 用 6–10 条短记录发散。每条换一个读者入口或要证明的关系。比较哪些方案能直接显示关键差异，哪些仍靠文字解说。先淘汰会引入错误含义、必须杜撰证据或无法在版面阅读的构思。若可见的动作和主次都相同，合并再发散。禁止用固定布局名、论文关键词或换皮代替设计判断。
3. 依照目标长宽比，各画 3–4 张低成本原生 SVG 小稿，使用同一组事实。至少画出核心变化、必要条件和信号归属。用语义色、形状、对应位置或纹理建立身份，标明示意。每个方案保留一个可核验的局部。草图不需要完整的排版、交付包或论文回填。
4. 独立读者只拿无推荐信息的 board.png 和空白观察表。按序记录每张第一眼理解、遮字还能看见的关系、最危险的误读。若主线都读错，回去重画，按新画板重新盲读。技术差异不能替代语义差异。图素相异仍可能是同一条流程。
5. 作者结合原文、盲读、版面宽度、信号边界及误读成本，逐张写保留和放弃的理由。只选一张主稿，必要时借用另一张稿的一处关系。说明具体修正。先封存选择，再精绘一张。正文、主张或入选关系发生实质改变时重开此步及受影响的下游。
6. 终审两人独立首读后，再检查实稿中是否仍看得见所选关系，是否解决草图误读。查证据和语义、遮字后的主次、图例、同尺度灰度和颜色、全部边界及走线。探索读者不能兼任终审。任何草图和构图研究均不得直接回填。

## 最小文件与命令

- concepts.json 含 version 1、source_sha256、claim_ids 和 concepts 数组。每项必填 id、question、entry、visual_relation、risk、focus（主张 ID 数组）、shortlist_reason。入围项另加 sketch（同目录或子目录的静态 SVG 路径）和 marks（主张 ID 到该稿可见图组 ID 的映射）。草图按入围项顺序编号 A 至 D。文字用 text 或 id 以 label- 开头的字形轮廓。省略白色画布矩形，保留能独立辨认且未被覆盖的图组。草图每张上限 2 MB。
- 盲读者复制 board/critique.template.json 为 critique.json，填独立 reader 及每张 first_read、without_labels、risk。不发送作者文案、选案或论文。先写观察再给建议。保留独立上下文与回执，字段中的名字无法证明独立性。
- decision.json 含 author、deck_sha256（取 sketch-method 回显）、primary（草图概念 ID）、reason、correction、tradeoffs 和 transfers。前者逐张填 id、gain、cost。后者逐个填 from（来源概念 ID）、claim、to（终稿图组 ID，已列入对应 claim 的 ink_ids）、why。至少保留主稿的一项可视关系。select-method 自动绑定观察记录摘要。
- evidence.json 取[阅读说明](method-reading.md)中的问题、来源、证据和 claims 等字段。选案时自动补齐 version 2、alternatives、selected、selection_reason 和 design。story.json 内嵌小稿与判断供重放，勿整份投给模型。

```sh
python3 -B harness/cli.py sketch-method --concepts concepts.json --out-dir board
# 此时先完成独立看图和作者取舍
python3 -B harness/cli.py select-method --deck board/deck.json --critique critique.json --decision decision.json --story evidence.json --out story.json
# 仅精绘主稿，保持已选局部的图元 ID 和可辨几何
python3 -B harness/cli.py letter-method --source paper.pdf --svg source.svg --width-pt "$WIDTH_PT" --out-dir typeset
python3 -B harness/cli.py compose-method --source paper.pdf --reading reading.json --story story.json --svg typeset/method.svg --lettering typeset/lettering.json --out-dir proof --summary
```

命令回显的轮廓距离只用于筛除近重复。程序去文字、统一描边、裁白边，比较旋转和镜像后的归一轮廓。差异占并集不足 18% 则拒绝。对入选图组先验证删除该组会改变可见像素，再在 96 × 96 轮廓上容忍一像素误差，双向任一未匹配比例超过 16% 则退回核查。阈值是工程检查，可能误拒近似图形或漏掉概念重复。选取有叙述意义的局部，勿拿单个点、装饰或新 ID 充数。若重绘确实改变关系，应更新草图重新确认。不同渲染环境须重建画板再选案。

WIDTH_PT 取自计划放置宽度。交付展示页另按[生产细则](production.md)整页验收。正式蓝图仍需完整解释和场景映射。机检不能确认审稿人身份、全图视觉质量、科学意义或最终场景和探索稿的语义等价。按计划记录单次构图、草图盲读、正式双审的实际模型计数，开发和回归另计。无日志时只报告已知运行次数，禁止把命令输出长度当 token 费用。


发散时用对象、关系或局部变化传达差异。盲读不清时修改表达，不在缩小后的图中追加次级说明。

使用 [批量构思与收敛](relay.md) 的 board、compose 一次提交同阶段的完整设计，保留原始证据与匿名盲读边界。


## 新计划读图要求

盲读者逐张写 keep 或 reject，可全否。作者保留每种表达会损失什么的记录。见[读图与版式验收](communication.md)。
