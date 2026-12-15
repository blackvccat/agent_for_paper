# 从论文问题到可检验的视觉设计

3.21 新稿须先执行[自主叙事和匿名复述](narrative.md)。先封存图内理解，再查看作者归纳或正文。重绘由 read_trace 的 recall 参数记录，旧版回查按原来的契约。

新稿同步执行[读图与分支复述](flow.md)。先依据论文区分方法、混合和纯比较图。重绘读者在 brief 前记录 read_trace，复核原文后提交逐支解读。

## 先决定读者应当看见什么

每次新制或重绘都适用。Agent 先按原文语言读方法、结果、关键表图、附录和限定条件。先用自己的话说出读者的疑问，明确比较对象、观察单位、参照、前提、反例和不该推出的结论。证据落到具体页段、列和样本群。先分清每个子图里哪些是观测、统计估计、示意、真实素材。遇到多种问题可用联合图、平行尺度或局部视图，给出它们的对应线索。下表只帮助提问，禁止按词检索模板。新问题由作者创造表达方式。

| 读者的任务 | 画之前先检查 | 审稿时尝试推翻 |
| --- | --- | --- |
| 判断差异是否稳定，定位异质性 | 分母、配对、偏度、多峰、离群、缺失、覆盖率、重复测量 | 平均值是否藏掉分群，分组后的结论是否反转，观察数能否代表独立样本数 |
| 辨认分布、校准或不确定性 | 原始值、权重、分箱口径、估计区间及构造方法 | 更换合理分箱或观察尺度，核对尾部、重复值与样本量，禁止用均值和误差条伪造密度 |
| 找趋势、拐点、效率边界、排序或消融 | 相同协议、横轴顺序、基线、预算、误差和确切支持范围 | 检查跨空缺插值、截轴、只挑赢家、非独立增量相加和范围外推 |
| 比较矩阵、时空模式、空间结构或网络 | 颜色量纲、中心、缺失、方向、邻接、比例、地理投影、投影可辨识度 | 调换类别顺序或移除颜色，检查视觉聚类是否只来自排序与投影 |
| 读出对象的变化、算法逻辑或理论关系 | 哪个实体保持身份，状态如何改变，哪一步可逆，哪些路径互斥 | 删掉关键动作、交换两条件，若画面仍成立就重构。隐喻必须能对应回实际对象 |
| 检查样本、失败案例、定性输出、显微或医学影像 | 同一对象、真实原件、裁剪位置、标尺、许可、统一预处理 | 追溯源文件和尺度，检查是否选择性展示、跨实验冒充配对。禁止生成或重绘原始证据 |
| 其他、新型或混合图 | 指定读者须完成的动作、量化可验证部分、保留原始材料 | 允许作者开发新图元。无法回放的几何要另附可核对的计算与源证据，拒绝强行套入现成算子 |

## 艺术指导

在原有构思中同时探索不同的**读法**。设想删掉标题后第一眼落在哪里，下一眼如何发现证据，哪处留白帮助停顿，什么形态只属于这里。选取真实对象、数据本身的形状或关键反例充当主角。对照一个有竞争力的替代方案，说明它在哪个任务上反而更好。比较同尺度小稿，主动淘汰只换颜色、换图标、换几何外框的方案。不要规定统一色数、黄金比例、固定插画或每图必须有图标。保留原有方法图发散、读者否决和独立双审。

先画证据，再用节奏、局部尺度、对齐、重复和断开强化关系。直接编码的数值位置、面积、颜色、顺序和比例不得为美化而改动。必要时保留简单的点或线。色彩根据材料、出版语境和分组关系选取，连续与离散量分开，检查灰阶和色觉差异，避免颜色单独代表结论。字体匹配论文，少量强调和短标签，图例放到读取处。图中、图注外和比较页均不另加小字解说。缩到论文实际宽度看一次，连同相邻页和图注再看一次。画面即便数值正确，仍可因层级、记忆点、拥挤或视觉误导被退回。

## 数据与图层

按需要执行，不启动额外模型。profile 仅按所需字段分组，返回精确记录数、缺失数、分位数、并列值与来源指纹，不将整表交给上下文。分组条数很大时先看总体。原始输入与声明需锁入计划。聚合表由论文原值逐格转录时需写页号和表号，逐值复查。若无足够证据，仅阻塞相应结论。

```sh
python3 harness/cli.py studio profile --csv data.csv --field value --group arm
python3 harness/cli.py studio render --study study.json --csv data.csv --source paper.pdf --svg author.svg --out-dir study
python3 harness/cli.py studio verify --study study.json --csv data.csv --source paper.pdf --svg author.svg --out-dir study
python3 harness/cli.py studio view --svg study/method.svg --out-dir fresh-reader-view
```

study.json 含 question、claim、boundary、reader_path、visual_choice、counterfactual、alternative，各写一个有内容的判断，复用已有主张。另填 width_pt、focus（实际可消去的图元 ID）、可选 label_pt、minimum_pt。用论文时包含 paper_sha256 与 passages（每项 page 从 1 起，quote 为该页连续原文），不带论文的独立数据研究使用 profile 与 body_pt。不带数据的论文概念图可省略 data 和 --csv。author.svg 为静态原生画布，viewBox 采用最终 pt 坐标，短标签按 typography.md 的层级规范。自绘轴、图例、注记、原生线稿，测量图层预留直接子元素 `<g id="plot-example"/>`。study 内 data 的最小结构如下，实际替换数据和设计决策。

```json
{
  "sha256":"<CSV SHA-256>", "kind":"observations",
  "observation_unit":"One independently sampled unit",
  "provenance":"Protocol, source and cohort",
  "scales":{"x":{"domain":[0,10],"range":[40,240],"unit":"mm"}},
  "layers":[{"id":"plot-example","op":"swarm","x":"value","sx":"x","lane":64,"half_span":22,"ink":"#38556A","weight":1.5,"missing":"report"}]
}
```

- CSV 每行一个记录，kind 为 observations 或 aggregates。默认拒绝缺值，显式 report 才逐层按所用列排除并记录。空字符串、NA、N/A、NaN、null 按缺失处理。where 精确匹配列和值的字符串。先查总体，再查每个面板的纳入和排除。不同分组共用尺度名。type 支持 linear、log、category，类别使用带中心点的区间。不要给空缺补零。
- layer 的 x、y 为列名，sx、sy 为尺度名。weight 是点半径、线宽或条带厚度。point 为二维点，可设 symbol 为 circle、square 或 diamond，按等面积编码。trace 逐组按严格递增的 x 连接且不跨已标缺失，pair 加 x2、y2，interval 加 low、high、interval_type（覆盖率与方法），bar 从定量横轴零位起，cell 加 value、height、breaks、inks（阈值处归高组）。色阶、轴和缺口标记须由作者明确画出并复查。
- 仅个体观测可用 swarm、quantiles、ecdf、histogram。swarm 垂直避让，横坐标不抖动。quantiles 在 lane 上画四分位段和 median_ink 点，按排序后的 (n−1)p 线性插值。ecdf 是右连续阶梯，sy 范围覆盖概率 0–1。histogram 指定等宽 edges 和计数 sy，左闭右开，最后一箱含右端点。超界、缺刻度依据或空间不足时改设计。复杂权重、删失和层次统计需另行计算，不能冒充独立观测。
- study/method.svg 和 editable.svg 可进入原生构图链，带上 lettering.json。verify 回放原料、图层、字形、缩略稿和 PDF。它无法证明原始数据真实、标签含义正确或美感达标。对原生算子之外的图，保留源脚本、逐值对应、实际图像与变换记录。不得把外部数据标成概念图规避审查。

## 比较与否决

同一研究问题的多个数据视图，用 `studio compare --candidate study-a --candidate study-b --out-dir board`，最多四份。使用 render 的目录。盲板按输入顺序显示去字小样，材料、问题、粒度和最终宽度必须一致。工具拒绝相同结构，不会按差别大小选赢家。独立读者记录哪一处能让其做出正确判断、另一构图更善于回答什么问题、是否应全部重画。保留选择理由和对应候选哈希。不同问题可以并列呈现，不能用此命令给它们排分。发布前仍需执行各自步骤的完整复验。

## 双审

盲读落盘后，各自在独立目录运行 studio view 或调用 Job.studio_view()。在 communication 的 studio 中带入 view.json 的对象（CLI 结果中的 view，Job.studio_view 直接返回该对象），填 first_fixation、next_relation、strongest_alternative、reason_to_keep。科学审读另填 comparison_basis、unsupported_inference，视觉审读另填 negative_space、print_risk。必须针对本稿给出可反驳的判断。不要互抄，禁止仅凭哈希签收。审阅不通过走 fail，通过时才填 decision 为 accept。Job.review 用 studio 关键字传递整项。

evidence_mode 取 concept（纯示意）、source_art（原始图像、外部可追溯证据或专用渲染，另填 source_fidelity）、measured（原生定量层）、mixed（含原生定量层的混合图）。mixed 还需 source_fidelity。后两种还要填 data_file、study_file，均为计划保护的路径，工具按原始数据重放 plot- 图层。用预览和归档的实际 SVG 复核，不跨稿复用。机器通过后，审稿人可以对任一实质问题否决。只针对具体缺陷重新构思，保留未变事实，按原有规则重新独审。
