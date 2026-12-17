# 从输入读到输出

适用于 flow_contract 1 的新计划。原文证据、对象变化、不同构图的匿名比较、必要图例、实测可追溯、原位小样和独立双审仍然有效。

## 作者

先读正文。就图的科学范围，追一件具体东西，写出什么进入、什么动作改变了它、哪一步能改变走向、每个终点交出什么。再试反例，去掉一条边会让人把哪个条件或评价量误当结果。比较不同构图的可读性，保留能一眼认出的对象、配色和版心。不要把输入、处理、输出画成三个固定框。输入和输出可以直接用有实义的样本名、图像或数值加短标签标明。入口仍不清楚才加 Input / Output，使用原稿语言。

- 传递画带方向的箭头。条件贴在分叉处，汇合区分同时满足、任一路、比较和回到下一步。反馈说明何时重算以及怎样退出。计数、筛选、聚合等动作就地命名。短标签靠近负责的对象。局部放大用位置、引线或编号表达。必要时给小型图例，避免装饰性箭头和大小字标题加解释。单位、轴标、数据和真实示例可直接标记。
- 纯结果比较只说明问题、单位、基线、差异和不确定性。不得把统计差异画成因果传递。混合图拆开生成链与独立评价。实测层按 Studio 的数据契约，概念插画不得生成或代替观测、真实输出和原始图像。

## 自由画布与回放

原生 SVG 使用最终 pt，零原点，宽高与 viewBox 相等。每个对象用独立 g，短名称使用其内部 label- 开头的唯一文字 ID。箭头落在对象真实墨迹外约 1 至 3 pt，避免同线重叠、穿字、越界。纯艺术草稿不加检查用的空点。flow 为 JSON 对象，字段如下。

- nodes 把组 ID 映射到短名称 ID。inputs、outputs 是组 ID 列表。
- links 由作者给出 id、from、to、signal、ink、kind、points。kind 取 flow、choice、control、feedback 或 evaluation。points 为起终点及拐点，curve 为 true 时用四点三次曲线。可选 width、head。choice、control 和 feedback 要有 guard 指向图上实际的条件标签 ID。互斥出口成组声明，每个出口单独标记。反馈用虚线。存在多种线型时在图中交代其含义。joins 把多入边对象映射为 all、any、repeat 或 compare。
- bind 将全部机制结点 ID 映射到图上对象。dependencies 将原始依赖 ID 映射到首尾相接的有向边 ID 列表，允许拆分。不得靠漏写原始机制过关。检查几何和连接不能证明信号的科学解释正确。
- 在 Studio 研究文件、首制 story 或重绘 intent 写 purpose 和 flow。method 与 mixed 必须有路径。纯比较写 comparison，原机制含 operation 不能豁免。旧式场景使用端口检查及 source_walks。Studio 和 Job.render(flow=…, purpose=…) 输入未加线的底图。首制将 flow 放入 evidence，并传入 harness.flow.route(底图,flow) 的 SVG，避免重复绘制。
- 执行 python3 harness/cli.py trace-method --svg base.svg --flow flow.json --mechanism mechanism.json --out-dir first。省略 --out-dir 并指定已绘制的 method.svg 可检查实物。未带机制文件时仅供试画。可执行最小用例见 tests/test_logic_layout.py。正文引用与交付仍走原门禁。

## 读者

科学和视觉读者先各自去字盲读与消融，再看带字缩印稿。打开作者说明和正文前各用自己的话记入口、核心变化、输出和最可能误读之处。重绘在 blind、studio_view 后调用 Job.read_trace(entry,change,result,possible_misread)，之后再 brief。未能复述或靠解释才看懂就退稿。审稿时重新对照原文、稿件上下文、分支信号、反馈与出口。读者不得沿用作者提供的答案。

每份 communication 记录的 trace 保留上述四项与所读 SVG 文件的 art_sha256。重绘由 Job 自动带入，review 的 trace 只补充余项。方法补 flow_sha256（harness.divergence.digest），walks 为从入口至出口的边 ID 列表的列表，覆盖全部分支和反馈，decisions 按带 guard 的边 ID 写自己的条件解读。纯比较补 baseline、quantity。旧式场景提供四项及 source_walks，逐项对应 required_paths 的 ID 和 dependency_ids。两位各自拥有否决权。机器不判定审美、读者真实独立性或自然语言语义，保留原角色与证据核验。

只传所需的稿页、短原文证据和紧凑回执。按需查看错误边与局部，避免把全量路径、图像、历史讨论反复送回主会话。审阅意见与交付指纹变化后重新核验。

## 方法图先验收逻辑，再做艺术处理

阅读正文并找出最难理解的操作。把输入、输出、先决条件、共享对象、控制与数据依赖、训练与推理、失败出口、回传目的地标到实际对象上。先画无装饰的逻辑稿并按最终版心检查。框的数量、方向和布局由关系决定。以下是判断问题，可以组合或省略，不能按标题关键词选版式。

| 论文中的困难 | 应从画面读出的事实 | 容易产生的错误 |
|---|---|---|
| 多个模块共享编码、路由或证据 | 共享对象只出现一次，分流和汇合的主体明确，框包含真实作用域 | 平级大卡片掩盖共享关系，同一条线在半途换义 |
| 全局位置重要而内部机制复杂 | 能从总图找到细节源，展开后追踪到最终输出 | 放大引线像数据箭头，局部里变量改名，重复执行同一操作 |
| 观测结果与机制解释并列 | 区分输入条件、真实测量、假设解释和几何示意 | 把比较关系画成因果，把概念小图当曲线证据 |
| 多模态共享计算或多阶段执行 | 对应对象在各面板保持身份，读者能找到运行、训练和条件切换 | 只凭颜色辨通路，把共享区域误读为三个独立步骤 |

先为主线和返回线留空间，支线靠近对应操作，跨区箭头在明确端口进出。边框、对齐、留白各自表达归属。无关联的信号不得借道另一模块，靠近或交叉不能暗示连接。局部放大只用索引、引线或共用对象身份。不要给阅读顺序、图例和分组边界加无依据的数据方向。

### 在绘图前固定关系，在绘图后对照实物

原 flow 文件中增加 scopes 数组。每项用 id、members 和 meaning 记录一组可指认节点和共享含义。有可见矩形或圆角矩形边界时，frame 指向单独的 SVG 边界元素 ID，使用不含子内容的独立边线。无框的对齐分组省略 frame，仍须人工查布局。放大区可用 detail_of 指向独立的总图节点。不要为满足检查将同一操作在图里重复执行。

分流、汇合及回传两端都要归入有实际意义的局部组。一整个外框无法代替局部组。简单直通主线没有最低框数要求。程序按渲染后的矩形外接范围查成员标签和无关线路，异形、不规则和隐式分组靠两人复读确认。不要把一条完整的环线视为处处穿框的许可。

```sh
python3 harness/cli.py trace-method --svg body.svg --flow flow.json --mechanism mechanism.json --require-layout --out-dir draft
python3 harness/cli.py trace-method --svg draft/method.svg --flow flow.json --mechanism mechanism.json --require-layout
```

前一条由无箭头的原生底图生成逻辑稿。后一条重放已含箭头的实物。先过该项，再设计配色、构成、局部插图及字体。定稿重跑，关系改动必须回到原文。

两位读者分别在既有 trace 下加 layout。grouping 指出框内外的对象和关系，route_space 说明最易跟错的线，reference_key 指明图例、直标或放大索引怎样消歧。scopes 与 junctions 分别按实际组 ID 和所有分流、汇合节点 ID 写出读者自己的判断。near_routes 按报告中每对近邻路径记录 edges 和 reading，明确是否有交换、合并或单纯交叉。检测只提供邻近提示，逐箭头与端点审查仍要全覆盖。未走 flow 的场景以实际连接节点的父组和多入、多出端口作为 scopes 与 junctions。以上内容在盲读封存后补交，不提示盲读者正确答案。

## 分叉归属

多个端口接在同一张表、同一张图像或同一个逻辑框上时，先核正文判断哪些路径共用输入、哪些读取不同字段、哪些由条件选择。把每条出线的起点向内延伸，观察它会不会让读者错认相邻的行或局部为信号源。如果共享整个对象，优先让两路从共同的可见出口分开。若确实分字段，分别锚在正确的位置。多点输出、反馈和分条件的关系可以自由排布。禁止仅为聚拢线条而改变信号归属。

trace-method 在 layout.junctions 给出各分叉的 origins_pt 与最远起点距离 span_pt。距离只供定位，不代表共享关系。封存首读之后，两位读者独立在 trace.layout.outlets 按所有分叉节点 ID 登记读法。每项写 kind（shared、distinct、conditional、mixed）、source（画面上哪处是共同或不同来源）、signals（逐条出线 ID 到接收者如何使用信号的简述）。每条一处具体观察，不用重抄路径。无分叉时可省略。若图与证据不一致，修改出线位置或归属后再复核，程序不能替读者判断科学关系。

原生场景遵守同一分叉归属检查。连接使用自身 ID，未命名的历史连接用 edge- 加从 1 起算的 connectors 位置。

## 在一个逻辑框内展开计算

对于承载内部机制的范围，使用布尔字段 unfold。标记后的范围需要实际内部箭头，从外界输入或图的起始对象进入，经局部操作到后继或终点。旁路经何处回归、不同输入在哪里合并，均须在原生路径中可见。多条并行线路可有不同出入口。纯分组、单个物件、总览标题或纯数值图不需要强行展开。trace-method 报告 scopes 下的 inside，列出 entry、exit、edges 及 conditions。条件列仅列明已画出的选择，仍须在原文独审时追查未画出的条件。

story-method check 对这些内部路径复用已有证据和局部标记。cues 选择每个阶段的具体视觉变化，不选择整框边界。选择分支可汇合，先后关系按有向路径验证。总图与细部间的对应线仅表示放大时，须与运算方向明确区分，不作为数据流重复执行。

## 印刷尺寸与结果归属（print_read_contract 1）

保留原有路径、出口、条件和匿名复述。先锁定不看正文和图注的首读，再由两位读者各自在现有 trace 追加以下短记录。禁止在盲读前发送检查结果或示范答案。

- outcomes 以所有 flow.outputs 的 ID 为键。每个值含 step（本人 walks 中通向该输出的一条决定性边 ID）和 finding（说明哪个可见状态、条件或操作导致这个结果）。一个输入分别触发的结果和一次同时生成的结果需要能分清。逐条有区分，不能从出口位置或人物身份猜权限。只需一句，无须再复述整条线路。
- trace-method 报告中的 layout.parallel_routes 列出平行直线段在最终印刷尺寸上重叠投影至少 3 pt、中心距至多 2 pt 或墨迹间距至多 0.75 pt 的路径对，各取最近处。曲线仍须人工逐端检查。阈值只提示风险。每对在 trace.layout.parallel_routes 填 edges（两个 ID）、relation（shared 或 separate）及 reading（共享哪段，或靠什么分清起点与归属）。无风险时可省略。与 near_routes 的交叉判断分别核对。若恰好重合却属于不同信号，或无法分辨，必须重排并重新盲读。
- 条件改变时若读者只能复述阶段名称，请就地放大一次状态改变、合并重复说明或调整图与原文排布。先删重复说明，再调整图例与标记。禁止缩小必要标签。允许不同构图讲同一事实。纯比较图走数值和标尺复核，不强加箭头。

局部记录示意，字段中的 ID 必须来自本稿。欠缺调用方证据时不得照填。

    "outcomes": {"result": {"step": "project", "finding": "The highlighted subset alone reaches the final projection."}}
    "parallel_routes": [{"edges":["a","b"],"relation":"separate","reading":"Upper route reaches the filter. Lower route continues to the reference."}]
