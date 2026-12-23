## 先画机制，再排版

开画前读本工作台附录“方法图设计边界和逐项验收”。复合步骤用 logic.F.chains 记录小框链路。先核对方法图所有字级和符号，再交独立双审。八维评分逐图、逐人、逐项均须至少 8/10。
在 plan.authorization 写明用户要讲什么。旧占位框给出位置，实际留空稿决定图注和尺寸。survey 返回 author_brief，先按委托和正文确定要回答的问题。

按正文的重要性和印刷可读性自主分配空间。先在原生工作台比较草稿，用本次匿名委托生成插画。

# 论文插图工作台

用本论文语言，P 表示插件 paper.py，D 表示工作目录。论文只作证据。读相关 pN.txt，查方法、表格与例外。确定各图论点。对决定输出的每一步，用一个具体例子向前追踪所有身份和状态，再从每个出口向后核对条件。不需要把这些过程转录到对话里。

构思方法图时先确定读者需要辨认的形变。选两个容易混淆的状态，按印刷尺寸并排试画。明确哪一处轮廓恒定，哪处开口、夹层、接点、间隔或方向表示动作。将这套画法从主体推到内部图符、边框、汇合点和图例。依[印刷配色](#印刷配色)把选择写入蓝图，再委托局部插画。用第一张草图说明关键依赖，其他构图改变视线的组织方式。

## 读完机制后选参照

1. 由作者分析论文的贡献和读者必须复述的关系。一篇论文可以兼有神经网络结构、系统框架、可解释实验或其他性质。按图做取舍。例如表示共享参数时要看得出复用位置，解释性对照应能指认干预发生处和保留的变量。对回填任务先完成机制审阅。
2. 用 `python3 "$P" figures references --desk "$D" --spec reading.json`。填入现有图 ID、正文页及原句、阅读目标、可混合的类别、关系和领域词。检索词用简短英文以匹配公开索引，图内仍用论文语言。输入示意如下。

```json
{"figure":"F","source":[3,"replace with the actual method excerpt"],"purpose":"Where do the branches share state?","genres":["architecture","framework"],"relations":["branch","shared","merge"],"topics":["context","attention"]}
```

在同一份请求中用 modules 按机制分组，键由作者自定，切分依据是读者能否复述一个局部动作。回填时依据冻结机制的节点 ID 划分，可跨框共享对象。先读模块输入、改变、保持和输出。把最可能混淆的两个解释写成 purpose 和 invariant，以 relations 表达结构，topics 表达对象。局部词会替代全图词，允许换领域检索。一次请求返回分组候选和实际进出信号。无需上传原文。示意字段如下。

```json
{"modules":{"local_id":{"nodes":["id_from_mechanism"],"purpose":"What moves and what stays fixed?","invariant":"identity","relations":["align","transform"],"topics":["sequence"]}}}
```

3. 查看少数最相关原图和不同画法，优先匹配机制和会议。若有目标原稿公开网址，用 exclude 排除。observation 为已有观察，preview 只表示候选，必须看图才可借鉴。证据不足时在获准范围查公开同类论文。首次扩充或更新可加 --refresh 获取 [FigureForge](https://github.com/qwdwqfwq/topconf-paper-figure-gallery) 公开元数据，也可用 --catalog 传本地 figures.json。只下载固定索引，检索在本机完成。无网时查已存观察及缓存，无法看新图就明确说明。图库的作品归原作者，勿复制坐标、插画、文字和研究结论。
4. 同一份 reading.json 增加 use 数组，每条含 paper（公开 https 链接）、figure、borrow 和 avoid，写清借鉴之处与可能造成的误解。重跑同一命令。可以附上本图原创的 finishes，例如 `{"project":{"taper":["E",0.18],"role":"main"}}`。首次 study 自动引入为 F_project，局部 scope 用 `{"finish":"F_project"}` 即可。改稿在已有稿件里编辑。无合适参照就按论文独立构思，不伪造来源。只有选用的笔记随图进入作者记录，不传盲审。
   在选定的 use 项上用 modules 数组标出借鉴范围。每个模块写自己的 device（读者将实际看到的变化），按需要写 labels，例如 `{"act":{"forms":["approved long form","approved short form"],"width":60}}`。只写同义且保留条件与极性的备选。工作台以实际字宽选择能放下的第一项，放不下就调整空间。优先让位置、轮廓和端口承担解释，保留原文术语、条件、单位、操作和必要图例。重复对象共用行列名，局部动词贴对应动作，变量贴端口。比较去字稿与正常稿，辨认哪一步只能靠一段说明才能理解，重画这一步。收窄的轮廓仅表示有依据的投影等方向性关系。外框已定时，只比较框内不同的空间编码，禁止把外框切成一串同形小卡片。

   初次 study 从本图参考记录引入 modules。可直接在原有 scope 的样式内给出 `"inside":[...]` 和 `"module":"local_id"`，inside 是以框左上角为原点的任意原生图元。局部子框名为父框名加 `_in_` 加局部名，依赖仍连实际子框。也可在任意层用 `["t",x,y,{"module":"local_id","label":"act"},11,"ink","r","m"]` 排印已选文字，在 inside 内可只写 label。既有版式可用普通 scope 配合跨框轨迹。改稿从 study 局部改写 modules，不要重取整篇。框内设计不得下载模板几何，颜料、符号和插画沿着同一对象保持一致。
5. 每次确实看过有新意的公开原图后，把原创短观察放入 add 数组，每条只写公开的 paper、figure、venue、title、genres、relations、observation。同一网址与图号更新原条目。只保留可复用的视觉方法，禁止混入用户论文内容。保存在 PAPER_FIGURE_LIBRARY 或 ~/.local/share/agent-for-paper/references，品牌和图库不能决定构图。

## 会议和图形语义

- start 从首页识别 ACL，用户明确时传 --venue acl，误识别用 --venue generic。按实印宽度设计。用 start 的 lettering，图内非标题、图例、数字和公式统一 body，仅结构标题用 title，实印两档均小于正文。保留图外原始图注。读取 basis 核对实际字族，数学和非拉丁脚本单独处理。优先重组、缩短和拆分，勿挤小字。其他会议依其规范和原稿。参见 [ACLPUB](https://acl-org.github.io/ACLPUB/formatting.html)。
- 先建立图内的对应关系。可以用收束轮廓表达编码到表示空间，保持长度、共享重复或单层算子可用等宽框。无证据不能暗示降维。序列保持顺序，掩码留位置，删除有出口，拼接保留各段，求和与并排不能混用。同图的叠层、残差旁路、训练与冻结都要有真实语义，不能靠颜色独自区分。让读者说明箭头落在哪一个对象。
- scope 的 taper 为 [窄边,两端各收进的比例]，窄边可为 N、E、S、W，比例在 0 到 0.5 之间。斜边端口按实际边长分数定位。不要同时用 cut 或 inlay。用 logic.F.signals 中的 `{"tower":{"frame":"encoder","label":"CLIP tower"}}` 和同一局部框之后的 `["key",x,y,"tower"]` 直接复用轮廓。线型和图符仍用原 signals。图例只解释有辨识力的记号。查看实印与灰度图，避免同一记号兼指两个概念。

## 四项职责共同完成一张图

- 科研员在 studies.json 根部放 logic，按图名组织。用 facts 绑定正文页和连续原句。每项注明 meaning。数据对照用 at 指向局部内的已命名图元；方法关系直接用 from 和 to 指定实际端口，自动绘制，勿再画重复 link。页码按 PDF 从 1 数。例 {"logic":{"F":{"inputs":["a_x"],"outputs":["b_y"],"facts":{"step":{"source":[2,"原文连续片段"],"meaning":"条件及动作","from":"a_x.E","to":"b_y.W","via":{"x":0.5}}}}}}。可选 ink、weight、tip、dash。via 可为转折点列表或两端之间的 x 或 y 比例。图名、局部、语义和布局自定。
- 审稿人查看 editorial.json 的 reviewer。unreachable 表示无法从输入到达的出口，dead_ends 是无法通向出口的物件，off_path 是未形成完整路径的关系。核对原文中作者根本没声明的路径、图形与实际含义。没有声明的关系不在自动追踪范围内。不能把空清单视为读者通过。
- 艺术设计专家比较配色与去字、去插画版本。用 track 和 carry 跟随具体对象，改变构图时保留仍有用的造型与身份。色彩和图案都要参与解释。
- 文本审核给受限标签提供同义选项。将 t 的字符串换为 {"forms":["优选短标","更紧凑的等义短标"],"width":宽度pt}。按实际字宽选用，不缩字、不自动改数字。人工核对符号、单位、否定、分母和文字是否重复画面。

## 每次执行的顺序

1. 读正文和版面。保留论文语言。用 start 返回的栏宽、跨栏宽、正文高度与字体作初稿边界。找图的首次讨论和前后浮动体。TBD 只标目标，不能照原空框缩字。
2. 先画能顺着读的线稿。一个可独立叙述的操作用一个可寻址边界。跨模块箭头指向接收操作，组内再沿子框到对象。分叉的每一端带条件，汇合标清是比较、合并还是择一。反馈与前进线用线型区分。不得把同级节点都塞进大框，让读者猜着跳。
3. 逐件做美术决定。入口物件、操作工具、重复单元、局部放大、异常项、被保留或删除的痕迹、分支接口、汇合处、返回对象和图例都要考虑。只选与本稿有关的部位。主要造型来自物件在方法中所做的事。用相同轮廓保留身份，用开合、切割、位移、笔触、色材变化表现状态。装饰集中在主体或边缘，不覆盖读数和留给端口的空间。缩小时无益的纹饰不要保留。不同论文自己选择视觉语言。
4. 用 figures direct 的 objects 将证据、图中动作和原生小稿关联。先装配获准图组的 study，再按下节决定需要的单件委托。精确图只用源数据和原生图元。
5. 对照改前与改后整幅、去字、撤图、灰度与 *.details.html，沿 *.walk.html 回读分支。paint 只提交选中稿。整页版式试排和独立双审各自保留实物。作者预览与总览不进入盲读。

## 全稿设计

先看每张整图，问读者会先看哪儿、下一步到哪儿、能否从结果倒追回来源。用户指出的区域是线索。除非用户限定，主动联查同稿中更重要的遗漏和冲突。将用途相近的造型并排比较，再遮住文字，看能否认出同一对象、同一状态或不同操作。必要时改关系、取舍、轮廓或布局。不要为填满清单而统一所有形状。

普通 study 在画面实际装配后输出 overview.pdf 和首页 overview.png。翻到最后一页看无名笔画、文字、数据标记与端口。表中为抽样，overview.json 的 instances、details 给出位置与所在框，figures 含轨迹和流向。repeated_in 是不同起点轨迹中相同 ID 的线索；不同空间可能重名。未画出的内容只能靠对照正文与整图发现。数据图要追到分母、尺度、参照、端点和误差；方法图要追到输入、状态变化、合流和所有出口。判断的依据始终是本论文。

在新稿中就地试作最影响理解的改动。用 `python3 "$P" figures revise --desk "$D" --study ID --spec edit.json`，只传变动的 glyphs、motifs、figures、layout 或 logic。改一个共用图符，逐处看最拥挤位置、例外状态和图例。若同形异义，拆分图符。直接调用的图符也可补 role 和 surface。按 study 返回的 overview.image_requests 处理，装配后用新 ID 和空对象 {} 再 revise 一次。若撤图反而清楚，在 details 中以 null 撤下。定稿前看整张图及其对应文字，主动消除无效装饰、误导性色差和贴线小字。

同一作用域中有可比较的 track 时，在这些轨迹之后用 `["accent",["上游","下游"],"信号名","retained",[0.5,0],[0,0]]`。位置由对象边界的相对锚点及 pt 偏移决定，信号在 logic 的 signals 中指定 shape、ink、label，图例 key 复用它。shared 或 unique 在两条以上轨迹中标出重复或独有的身份。removed 在前一条标出消失项，introduced 或 retained 在后一条标出新增或保留项。仅在论文允许跨轨迹追踪同一身份时使用。两条轨迹间仍以 carry 传递身份和画线，不能用标记代替关系。

## 印刷配色

方法图从构思起按 [B 版](color.md) 选择语义色。默认 jade-iris-v1 优先于下方白底印刷建议。沿用 imprint 记录工艺和模块角色，选色取 press.method_inks。

### 用户指定白底时

start 的 press 列出参考页和建议墨色。复核参考页，排除无关图表。theme_fallback 表示原稿没有可靠框线色，按论文对象自选主色与重点色。先辨别要追踪的对比，让线型、直接标记和字重承担部分信息。避免每个阶段各铺一种底色。先看纸面与主线，再看局部。灰度下如有歧义，给路径加线型或在数据标记上加形状、纹理和直标。不要拿明度差替代复读。

签发稿用蓝图 art_direction.imprint。普通方法草稿在 direct 根部写 press.imprint，纯矢量稿直接在 study 写。先看 start 的 press.imprint 建议，自主选择 stock 为 auto、monograph、mineral 或 swiss。不同论文可以选不同油墨、视角和造型。形态由作者构思，以下参数仅示意接口。

```json
{"imprint":{"stock":"mineral","inks":["slate","ochre"],"radius":2,"containers":{"part_outer":"group"},"craft":{"view":"Straight overhead","contour":"Clean dark edges and a narrow open notch","detail":"Repeat this cut at both printed scales"}}}
```

在每个 visual_treatments 条目中写 frame。plain 是白底黑框，main 是主干描边，focus 是关键操作，group 用暖灰容纳多个步骤，aside 表示辅助。容器用 containers 指向“局部名_框名”。普通稿也可在 scope 的 role 或 press.frames[图名][框名] 分配。普通框和重点框均用白底，至多两处重点通过实色描边、图符或字重识别。浅色仅用于有意义的局部细节。半径用 0、2、2.5 或 3 pt。承接箭头的边界要连续。group_dash 只给无端口辅助底框。

正文、线、底纸、分组、主干、重点依次用 print.text、print.line、print.paper、print.ground、print.main、print.focus。palette 可给这些名字起局部别名。局部浅色使用同套 print.wash 或 print.tint。旧稿按封存版本重放。正式数据、原有色阶、原始观测和照片保留原义，单独绘制。新图表可取 print_profile.chart_series，表头可取 table_header。

craft 仅写可公开的形式语言。按对象接触点和印刷大小确定 under、surface 和 window，工作台把相同墨色、轮廓与视角送入匿名委托。检查生成物。缩印后形体、线重或光影不合适时，在 study 或 revise 提交 redraw。键是挂载素材名，feature 说明借用的可辨特征，marks 从物件窗口左上角起，以 pt 重绘。可用 box、path、dot、mark 和无箭头 line。标注、数值、连接、方向和证据留在科学层。原稿随可编辑包保留。检查撤图稿、灰度和小尺寸稿，确认同一物件没有换身份。

```json
{"redraw":{"asset":{"feature":"Narrow open notch on the working edge","marks":[["path","M1 1 H13 V6 L10 8 L13 10 V15 H1 Z","print.paper","print.main",0.85]]}}}
```

## 先做最难读的局部

先在真实成图字号下试画最易混淆的一对状态、最拥挤的一次连接或最接近的一组数据。确定主次轮廓和留白、明暗关系与强调色的用途。用同一研究物件的细节贯穿全图。问清每条框线围住什么、每个符号在操作后哪里发生变化。装饰只留在不承担数值的部位，主图退回版心大小后再做取舍。插画、边线和标记的笔触应相互呼应。没有固定的配色、纹饰和排布。

- 用顶层 finishes 为本稿不同职责的边框命名。在 scope 写 finish 引用，局部属性可覆盖。cut 为切角长度，inlay 为 [色名,内距,角线长度,笔宽]。跨框线在直边上正交穿越，框线保持连续，禁止白色遮挡或断口。旧稿 opening 在改稿时失效。index 为 [自绘图符名,序号]，配合 header、inset 和 margin 给文字留足位置。先保证线端归属，普通操作可保留素边。
- 顶层 glyphs 自行命名图符，每个有 w、h 与 marks，尺寸用印刷点。用 path、line、dot、box、t 绘制局部，颜色和短字用 $ink、$letter 传入。用同名 shape 或 mark、track、row 按原尺寸实例化，key 自动共用。按实际概念设计轮廓、负形、开合、边缘和高光。非证据的复杂表面走单件加工。撤下插画、去掉颜色时仍须能看懂精确的标记。

## 主体与图标一起试画

### 框内讲解

mechanism prepare 后先读 mechanism-context.json。按对象检查原文相邻句是否另有分支、被总称掩盖的不同变换或例外。需要时在批准前修订机制。给 reading.json 的对应 modules 条目加 variants。各分支分别有 source（页码和逐字引文）、w、h、marks。用 ["variant",模块名,分支名,x,y] 按自身概念放入局部，不限定横排或纵排。先表现操作差异，重复的共同结果只绘一次。

在 reading.json 的 modules 中给任意模块定义 states，模型名下面按部件名存放原生图元数组。用 ["state",模块名,模型名,x,y,替换字典] 在实际图中放置。空字典显示原态，替换字典只覆盖同名部件，空数组代表移除。用 - 作匿名图元名。关系连线仍走真实端口。选择同一对象最能区分机制的变化，不规定布局。

先找一条不读图注也成立的主线。读者如何从任务和约束走到可观察的结果？给回答同一问题的 modules 下 labels 中的 runs 标签加相同的 thread 字符串，内容是作者提出的短问题。source 指向正文页和连续原句。references 会把分散在不同模块的实际用词及宽度列在一起。用同一 label 引用排入图内。逐步读图会按问题同时高亮相应的印刷字形，问题本身不印进图。对照对象、保留量、变化量由论文决定，联读不产生额外箭头。缩小看全图能否说出这件事，放大后逐个看子框，缺对象就让操作作用在可识别对象上，缺判据就对齐分歧处和结局。不补论文没写的细节。

按输入、作用、可观察差异思考，画法和方向自由。先在 references 的各模块列出相同输入会产生哪些不同结果。对照参考论文和相反用法。先排最重要的变换，给物件的前后状态留位。若去掉某个词后读者仍能复述同一动作，就把空间还给对象。若去掉某个条件会读出不同结果，把它贴到分叉或操作上。训练超参、推导和图注已有的背景通常留正文。实现者不得把局部的语义清单当成要印出的标签列表。

scope 的 inside 可包含任意具名子 scope，caption 可为短词、模块 label 或 runs，会按实印字号在算子内居中。父 scope 的 transfers 是一组独立的局部连接。每项给出 from、to（如 a.E、b.W，以本框原点计的真实端口）、action（留在审阅页的变化说明）及 anchor（该节点的已批准原文锚点）。自由稿给 source 数组。via 用本框的转折点，可选 ink、weight、tip 和 dash。入口、出口可以多对多，状态物件和算子均可嵌套。预览、撤图、签发和逐步读图共用这些路径。跨模块依赖由正式机制负责，局部箭头仅展开原文已确认的动作。梯形的窄边由读图方向确定，不代表测得的宽度。保留为形成同一操作所需的最少子框，避免把每一个名词单独封装。

### 动作与数学标签

先从原文找出可能同名的操作，沿输入到输出逐段读。列出执行者、变换对象、条件和保留项，判断哪些已由画面明确。组件名不能代替动作，跳过局部步骤不能读成完全跳过。核对公式原页，特别是字符提取丢失的重音、上下标、逆、求和范围、逻辑连接和单位。终端返回的字面量保留原拼写。只保留会改变读法的局部记号，不用长公式补叙事。

在 references 的模块 labels 内可按作者自定的键写 `{"runs":["State ",{"math":"h_{t-1}"}],"source":[3,"连续原文"],"reading":"前一时刻的状态，作为本次输入"}`。这里的来源和释义仅供本地阅读，按实际证据改写。普通词、字面量作字符串，数学片段为独立的 math 对象。用原文匹配的字库和 LuaLaTeX 合批实测，按返回记录中的 widths_pt 给标签留出空间。可直接在框内用 `["t",x,y,{"label":"自定键"}]`，或就地写 runs。普通文字与数学共享基线。以图中对象表明操作方向与主体，保留与正文等大的基字号。查看 editorial.json 的 copyeditor.readings，回看有疑义的原式。SVG 保留 data-latex，源稿的 runs 可改，PDF 公式为矢量轮廓。缺少 TeX 时显式说明，保留未完成稿。

### 同一物件的科学层和插画层

在 references 返回的 consider 里逐个看模块，尤其留意 inside 内的局部物件。先画出删去插画仍然成立的科学状态。沿阅读路径挑出最容易混淆的实体，设计能帮助辨认的材质、轮廓或器具。以同一物件在不同阶段的身份组织复用。几何形状本身是证据或没有合适的外观时，在模块里写 native_reason。

在有插画的模块内填写 appearances。键由作者自定。每项包括 node（本模块节点）、public_subject（可公开的无字外观）、purpose（本地说明如何辨认）、allow_generation（明确为 true）及 min_size_pt（最小印刷宽、高）。重复使用同一个键时只在首次出现的模块登记一次。随 use 写回 references。冻结蓝图时会把这些外观放进相应实体的 asset_slots，第一个场景 ID 仍供接线。已冻结的蓝图只采用获准的部分。未签发的自由稿可由 direct 的 objects 或 art_figures 指定图号。

在 direct 的 medium 与 inks 中定下本篇的笔触与用色。宿主代理取 image_requests 中的 arguments 交内置生图工具，不传正文、机制、内部标识或图中文字。验看原始素材后用 figures mount 挂载整张素材页。局部绘图使用 `["appearance",key,x,y,w,h,under]`，under 可用局部轮廓列表。首轮为会复用或调整高度的载体写 {"w":原宽,"h":原高,"marks":轮廓列表}，撤图和缩印时自动等比适配现有插画槽，文字和精确刻度仍独立排版。科学前景在外层另绘，印刷稿和撤图稿共用端口。初稿没有素材时显示原生轮廓，study 返回未完成请求。挂载后用 revise 复合，跨状态复用同一键。核对彩稿、灰度和撤图稿，确认插画确有辨识收益。缺工具时如实保留原生稿并披露，不能记作已调用。

把试画放在第一轮设计里。对照原文，选出最能讲清方法的形态变化，再向前后追踪同一物件。由对象的轮廓、材质、尺度和动作决定哪些位置值得试画。优先表现正在发生的操作，连同有辨识价值的小图标、次要分支和重复物件一起探索。若有多种有价值的候选，主动多试。不要因原生版能用就放弃创作，也不要指定数量。准确的符号、条件、连线、状态、文字、计数、实测标记与数据仍由程序绘制。任何真实影像、精确再现或观察证据必须使用原件。

1. 在 direct 的 objects 下给局部的 drawing 写原生 under 轮廓与精确 marks。under 只含无标识的 box、dot、无箭头 line 或 path。图符在 glyphs 中同样分层。为有潜力的对象和图符各写一个 illustrate，值为对外匿名的一句话，或含 subject、view 的对象。例 `{"illustrate":{"subject":"匿名外形","view":"本文特有的视角、动作、材质、留白","window":[0,0,32,25]}}`。不写 window 时取整个对象。前景和端口永远留在 marks。主体外观可只占一部分，别遮挡判读区。精确图元用 role 为 measurement，原件可设 allow_generation 为 false。字段约束不能代替作者辨别证据。
2. 按论文风格指定顶层 medium 和 inks。feature 为预想的最小特征宽度与短边之比，可按画法填写，默认主体 0.045、图标 0.075。通过 stroke_pt 设定制作预算，默认 0.65 pt，最低 0.6 pt。这些是本工作台的估算。anchor 为窗口内接触位置的水平与垂直比例，默认居中。原有 carrier 加 surface 仍可使用。轮廓过细时重想版面、简化剪影或放大位置，不能虚报特征宽度。
3. 第一次 study 检视整幅原生稿和 overview。explore 按实际连线列出主体线索，icon_studies 列出仍未规划的图符。两者只在本地供创作判断。不漏掉无端口的次要对象，也不要因图例重复而另做一张。还没尝试的合适候选可用 revise --study 补齐。给已具备 under 的共用对象传 `{"illustrate":{"对象名":"匿名外观"}}`。修改图符用 glyphs 传该图符完整定义。主体缺少可撤除的外形时，先在 motifs 里补上，别让模型接管精确画面。
4. 当有生图权限与工具时，作者在当前工作流直接执行 overview.image_requests。检查每项匿名性，只有 arguments 交给内置 image_gen。不要发送本地 action、论文文字和位置清单。按[混合管线](hybrid.md)处理，兼容画风的主体和小图标优先合版，每批 4–8 种，画面分区只用于素材切分。不得再将 direct.miniatures 或 overview.json 的 commissions 重复提交。逐件检查物体、风格、空白、边界和文字污染，用 `python3 "$P" figures mount --desk "$D" --part PART --image FILE`。如分隔偏离，可用 --spec 指定各图符名对应的归一化窗口。先看原件再装配，避免把错误内容写入已固定的素材。没有内置工具时只做原生结构校样，标记未完成的必要委托。
5. 同批装完，用 `python3 "$P" figures revise --desk "$D" --study ID --spec empty.json` 复合，empty.json 内容为 {}。逐页看 trials.pdf 的原生与插画局部，退回完整印刷稿和灰度版检查拥挤、端口、文字及身份。局部对照会同时撤掉参与试画的外观。相邻状态混淆时可以单独撤除再对照。artist.miniatures 记录各件真实采用次数和原因。字面受挤时先调空间，复用原件。精确图形更清楚就撤下多余外观。用 `{"illustrate":{"对象名":null}}` 撤下主体，用 `{"details":{"图符名":null}}` 独立撤下图符。其余同批成员和旧版均保留。无效或者不合适的尝试无需反复重生成。

## 小部件的印刷设计

字形、图标、图例和对应信号统一做共用设计。让使用者一眼读出保留、替换或舍弃的实体。按最终印刷尺寸放大关键差异，保持必要负形与接线空间。看一组最容易混淆的状态，再决定取舍。使用上节的普通试画流程。

## 用设计回答数据问题

先找读者要比较的量、分母、单位、基线和不确定性。分别试画两种对比关系，选能在原尺寸直接读出方向、量级与例外的一种。配对才连线，有交叉计数才画流量，只有汇总值不能画成分布。点、区间、密度、残差、矩阵、时间序列等按证据自由组合。按需近端标数、留出零线、把网格降到背景。用不同端点或纹理兼顾灰度。标记形状不得改变区间长度或暗示额外精度。

- 先声明 scale。["ruler","x","尺度名",起线位置,带符号的引线长度,[数值,[数值,"刻度文字"]],{"ink":"网格色","text":"字色","pt":9,"gap":3,"weight":0.6}]。可转 y，正负决定网格朝向。只改显示格式时保留原值。
- ["interval","名","x","尺度名",中心行,起值,止值,厚度,样式] 共用上述尺度，可沿 y。样式按需组合 fill 底色、hatch [色名,间距,笔宽]、ink 中线色、weight、caps 端线、start 和 end [自绘图符名,色名,可选短字]。用原值画差异、覆盖、区间或单点，自动记录数值与位置。事实 at 指向区间或 名_start、名_end。逐一核实统计含义、原值和来源。结果图和方法图可共用字形与线质，切勿强迫它们共用结构。

## 视觉开发先于布局

在真实版心做一件有独立审美的作品。最难的操作是主角，读者要能追踪一个具体对象经历什么改变、走向哪个出口。为每个关键动作构思可画的局部。不把整幅方法图当作一个局部。先画实际对象的内部关系，后用工作台编排它们。

先比较两种表达。可以画同一对象经历操作前后的差别，也可以放大真正影响决策的局部。遮住文字，陌生读者会认为输入是什么、谁在行动、什么发生了变化？把插画移到邻近步骤仍然合适，说明它只表达了泛泛的动作。优先把这个空间留给有区分度的对象、状态和转移。单个案例中的专有物件不能替代通用机制。数据图中的装饰不能变成虚构观测。

先从论文版心、原有字体、插图线质与研究对象选定媒介、视角、轮廓和色彩。重复对象共享一套视觉语言，变化出现在影响判断的部位。用相同的高光、边角和负形维持识别。色彩与材质可以鲜明，缩小后应当先看清对象及转变。没有物理外观的计算过程可以直接画细致的文本、序列、结构、局部信号或其他实际输入，避免为抽象动词逐个配道具。

**方向文件与可编辑小稿**　写 direction.json。顶层给出 palette、可选 glyphs、objects。为每个局部起短英文 ID，在 objects 下写以下字段。
- figure、part、node 分别对应 studies.json 的图名、局部名、该局部的 scope 名。offset 为相对该框左上的 [x,y]，单位 pt。source 为 [正文页码,连续原句]，action 说清该处的对象变化或案例作用。原文与本地动作留在工作台。
- drawing 含 w、h、marks，可用 under 画底层。使用下面的原生图元，自行设计造型。优先画出影响判断的差异。先运行 `python3 "$P" figures direct --desk "$D" --spec direction.json`。检查返回的 print 和 ink。若使用 illustrate，先进入 study，由真实布局发起试画。工作台把这些图元装入对应 scope，自动写入事实定位，随父框移动。不要再在同处放 art 或重复画一次。
- 已有不可拆分的整张素材委托可沿用 subject 和 surface，同一处勿与 illustrate 混用。subject 为可对外发送的匿名对象，surface 含 view（视角和可见外观）与 window（相对 drawing 的 [x,y,w,h]）。顶层 medium 描述本稿画风，inks 从 palette 选色名。重新 direct，只把返回的 prompt 发给内置 image_gen。提示中不得写私有原文与数据。图像只承载可移除的外观，身份、文字、线框、数量和条件仍用 marks。没有工具或授权时移除 surface，在原生小稿补足必要图形。
- 检查原图后用 `python3 "$P" figures mount --desk "$D" --image FILE`。如需手动分区，加 --spec windows.json，值为原图比例 [左,上,右,下]。看 art/print.png 与撤插画稿。检查侧重点能否与正文、落点和附近符号对应。已挂载的合格素材可复用。
- 局部改稿在 edit.json 的 objects 下只写受影响的对象，用原 ID 和原模块定位。figures revise 能原位替换该框的旧 art。去掉 surface 时保留原生绘制和已有走线。旧版 art、bindings 仍支持复绘和单件委托。

定量图从原始数值复算，选择支持论点的视觉编码，画出比较本身和关键差异。体现分母、单位、对照与有据的不确定性。量相等不表示观测相同。

## 单件加工与复用

凡需独立加工的非证据载体，在主体 direction.json 的 details 中按素材 ID 填精修版本 ID。每件另写一份只含该素材的 direction，含 art、medium、bindings。运行 `python3 "$P" figures direct --desk "$D" --part ID --spec detail.json`。使用内置 image_gen，仅可用获准的概念素材作风格参照。检查无文字、无水印、比例与缩印可辨性，再用 `python3 "$P" figures mount --desk "$D" --part ID --image FILE`。工作台按 details 自动装配。返修换新的 ID 并在 edit.json 的 details 中仅替换该项。旧版与其他部件不变。生图失败时记录原因，明确改用原生替身。

重复元素在 studies.json 根部 motifs 中定义 w、h、actor、window、under、marks。画布用 ["item","实例名","造型名",x,y,{"$色":"色名","$字":"真实短标"}] 复用。占位名替换整项。身份、顺序、状态和数量始终由矢量层决定，重复制品不用每份重新抽图。

## 线框、路径、图例

- layout 的任意父组可以放 scope，含 id、title、ink、fill、pt、radius、weight，pad 控制内距。成员变动会自动重算外框。局部操作写 ["scope","名字",x,y,w,h,{"ink":"色名","fill":"底色","title":"操作"}]。加 art 与 window 可嵌入素材，窗口相对该框。实线框供跨模块连接，port 只定位局部几何，不得单独代表不可见模块。用局部ID_名字.E 等连接，可用 S.0.75 精确指定边上位置。
- 方法的 logic.facts 对接两个 scope 时默认正交避让。via 可指定 auto、折点或比例。先安排主线，保留反馈和分支通道。相邻线不得共段换义。若已有 carry 表达同一关系，在该事实写 "carry":["局部ID_前组","局部ID_后组"]，由同一组实际笔画表达，勿再加总箭头。
- 在每图 logic.signals 中按自定名称写 label、ink、dash、weight、tip 或 shape、letter。关系用 signal 引用，["key",x,y,"信号名"] 自动同形同色绘制图例。重复图符可用 ["symbol","实例名",x,y,w,h,"信号名","字"]。条件直接标在支路上。避免一色两义，不用装饰代替编码。
- 查看 *.walk.html，用方向键一步一读，观察起点、落点与当前作用域。回到普通整图，核对全部出口和图例，尤其汇合是否被误作相交，去掉插画后能否理解逻辑。editorial.json 同时记录框的包含关系、素材位置和印刷尺寸。

## 以操作物件为单位构图

写一份可编辑 studies.json。方法图采用局部物件组合。每个物件是一个自绘场景，单位为印刷 pt，使用自己的左上原点。关键场景用 actor 指向已生成的素材，window 预留其操作区，under 画底层，marks 在物件上画出精确的作用部位与过程。演员的实际端口为 face.E 等。无插画的局部省略 actor 和 window。用例子和实际动作取代段落或小字。只给真正的逻辑作用域画框。

layout 是由作者自主设计的空间层级，每张图可不同。每个组合设 axis 为 x 或 y，items 放局部 ID 或嵌套组合、间距 gap、四边空隙 pad 和对齐 align（start/center/end）。尺寸自动求和，沿垂直方向取最大值。摆好后在该图最外层 over 中以 link 连接不同局部，端点为 局部ID_内部ID.E 或 局部ID.W，自动跟随重排。每个局部只出现一次。按科学内容决定布局，完整画出分支、反馈与再汇合。自由几何也可改用下方手工编排。

```
{"palette":{"ink":"#…","色名":"#…"},"figures":{"图名":{"局部ID":{"w":宽,"h":高,"actor":"物件ID","window":[x,y,w,h],"marks":[…]}}},"layout":{"图名":{"axis":"x或y","items":[…],"gap":间距,"pad":边距,"over":[…]}}}
python3 "$P" figures study --desk "$D" --spec studies.json
```

看返回的整幅 proof 和局部去字/去插画样张。调整源稿或层级即可自动重排。满意用 `python3 "$P" figures paint --desk "$D" --study ID` 提交刚才的实体物件与布局。无需第二份文件。纸张、数据及对齐问题集中校样。已启用外部双审时末行写 EDITION 加空格和 16 位编号即停。

## 图元

每条是一个数组，以下写法用字段名表示需替换的值。可选尾项可从末尾依次省略。名称 id 在局部内唯一。无需接线时用 "-"。标签用论文语言，精炼到物件名、动作、数字和判断条件。会议和原稿优先。缺少依据时普通文字 9–10 pt，少用 8 pt。字宽按实际字形，返回碰撞的文字需移动或缩短。

- ["art","物件id","素材id",x,y,w,h]。按原比例居中，端口自动吸附到实物外沿。可在其前后画内部叠层、刻度、遮挡与线框，use 复用时也能更换素材。构图时去掉插画仍要看清科学事实。
- ["t",x,基线y,"短标",9,"ink","r","s"]。字形 r 常规、b 粗、h 衬线、hb 粗衬线。对齐 s 左、m 中、e 右。
- ["frame","id",x,y,w,h,"色","短名"]。开口框，标题横跨上框线，上方留 7pt。["box","id",x,y,w,h,"填","描",0.8,圆角]。["port","id",x,y,w,h] 给自绘物件定义隐形边界。
- ["mark","id",x,y,"形",w,h,"色","字"]。形为 sheet 折角单片、leaf 叠页、slab 多层菱片、disc 实心双圈、ring 空心圈、cut 切角印、hole 划除槽、grain 颗粒、lozenge 菱形。字可省略，最多一两字符。圆形 w=h。leaf 宜至少 18×24。
- ["flow","名",x,y,u,v,"x",每单位厚度,端条厚度,组间距,[["来源ID","去向ID",数量,"端色","带色"],…]] 从真实交叉表生成分流、合流与两端小计。水平用 x，垂直用 y。起止两组的左上角为 (x,y) 与 (u,v)，按首次出现排序。带色可省。名_in_来源ID 和 名_out_去向ID 是可接线或绑定事实的端条。只知道两边总数时禁止虚构对应。
- ["track","组",x,y,"形",w,h,dx,dy,[["身份","色","字"],null,…]] 以身份定位，null 留出空位。["carry","前组","后组","S","N",线宽,箭长] 只连相同身份，消失与新增项自动记入编辑记录。跨局部时用 局部ID_组名。仅在原文或明确示意中存在同一身份时使用。
- ["row","id",x,y,"形",w,h,dx,dy,["色",["色","字"],…]]。一组相同节距的物件，每个可接线，id 后加 1、2…编号。["dot","id",中心x,中心y,r,"填","描"]。
- ["path","SVG路径d","填","描",0.8]。自己用曲线发明专属物件、剖面和图解。["line","色",线宽,箭长,[[x,y],[x,y],…],"3 2"]。箭长为 0 时无箭头，末项虚线可省。
- ["link","a.E","b.W","ink",1,4]。用实际物件的东西南北边 E W S N 连线，默认曲线。可写 a.S.0.25 在底边四分之一处。可选第七项是折线路途中的转折点 [[x,y],…]，第八项虚线。作者负责避障，勿穿字。每个分叉都有终点。
- ["scale","s",[数据下界,上界],[空间起点,终点]]，后面的数值坐标可用 "@s:数值"。["band","色",x,y,u,v,厚度] 左右端上沿坐标，宽度守恒。共用尺度或不同基准须明确。
- ["strip","组",x,y,"y",每单位pt,横向厚度,[["段",量,"色"],…]] 沿 y 按原始量切分，沿 x 时厚度为纵向。每段得到 组_段 端口。["stream","起组_段","末组_段","色"] 连接两个等厚切片，自动画守恒曲带，可任意拆并或重排。自由指定切片位置与间距。
- ["use","a",x,y] 精绘中复用局部，端口 a.E 或 a_局部id.S。可多次变体 ["use","a",x,y,"新名",{"原色名":"新色名","原字":"新字"}]，连接 新名_局部id。复用你的造型和内部结构，表现身份不变而状态变化。

流带交叉处需要灰度分离时，stream 的颜色或 flow 单行的可选带色可写成 {"fill":"带色","trim":["内边色",内边宽度]}。内线绘在原始带宽之内。保持首尾数据宽度，带宽不足时取消内线。

## 可选的自由编排（仅用于未提供 layout 的图组）

```
{"study":"上一步返回的study","figures":{"F1":{"w":宽,"h":高,"marks":[["use","a",x,y],…]},"F2":{…}}}
python3 "$P" figures paint --desk "$D" --spec plates.json
```

检查实际成图和有插画时输出的 .vector.png，去插画仍要能核对逻辑。一次集中修正标签、箭头端点、尺寸、科学错误和空间分配，修改源稿后按同一命令再画。保留选中 edition 和文件。外部协调负责审图时，末行写 EDITION 加空格和 16 位 edition，交稿即停。读者拿不到本页或构图意图。只看审阅意见中与原文一致的发现，按真实机制改画，不将意见写入图中。


## 在原稿基础上返修

从 review 输出的 edit.json 开始。运行 `python3 "$P" figures revise --desk "$D" --spec edit.json`。沿用原局部名，只给变化的属性，例如 {"from":"原edition","figures":{"图名":{"原局部":{"marks":[…]}}}}。marks 整组替换，缺省的 actor、window、under、布局与证据继续保留。删除非证据插画时显式写 actor 为 null，并检查移除后的信息和画面。只改字时用 {"wording":{"局部内唯一原字":"新字"}} 代替 marks。若原字有多个候选，以首选原字定位。logic 下的 facts 只交回本次变化的关系，每条按 ID 独立替换，设为 null 可移除。核对新旧校样，选定后以 paint --study 固化。自由编排的稿件用 paint --spec 提交 {"from":"原edition","study":"新study"}。独立读者只拿新图先盲读，不能读内部记录。

只需原读者复核修正时，可在同一 Codex 环境用原 review 参数改为 figures recheck，--edition 指向新稿，--out 仍指原审阅目录。两名读者各自续读一次，informed/costs.json 含首审用量，不重复相加。知情复核不能代替新稿独立盲读，不作签发依据。


## 试排与交接

study 和 paint 会把各栏宽、实际字级和候选高度写入 editorial.json 的 copyeditor.fit。可按论文在 publication 的各图名下写 role（main 或 detail）、minimum_pt、reserve_pt 或 available_pt。recompose 意味着要重编布局或查清版面，不能盲目缩小。

获准重排且有 LaTeX 源稿时，写 slots.json，按图名列 file、label、slot（占位符整行，不含缩进），可加 before 对象，以 file 和唯一 line 为候选插入点。运行 `python3 "$P" figures fit --desk "$D" --edition ID --source PDF --tex-dir SOURCE --spec slots.json --out TRIAL`。把 column、spread、preferred 下的改动文件分别覆盖到三个新的受信任源稿副本，按原稿规则禁用 shell escape 编译。核对整页、页数、引用距离、断栏、标题与表格。保留原文和图注。只移动浮动体和调整为其留出的空间。未授权时仅报告候选尺寸。此步骤只输出空位，不会执行稿件或回填。已授权且实际变更分页时把新底稿作为独立版本重新勘测和审阅，原位保真以锁定后的底稿为基准，另行报告重排造成的差异。

编译后用 figures fit 再读实页。给原 slots 的各图补上 caption 和 discussion（原稿图注及核心讨论中的唯一短引文）。提供 trials.json，键为 column、spread、preferred，值为各自编译 PDF 相对于该 JSON 的路径。以 --compiled trials.json 替代 --tex-dir，--out 保持原试排目录。comparison.json 按实印字号和图文距离建议候选，preferred 只是移动浮动体的实验名。正文跟着图换页时重新定位。实际查看建议页、相邻版面和页数变化，核对提交限制。遇到多个匹配时重新选取片段。

## 回填方法图时直接在工作台签发

一个图位用一个新工作台。多图排版如需同步改变正文则走 production.md 的整稿路径。独立草图可以停在 paint。这里的弹性来自作者选对象、构图、材料和端口。程序从同一份已批准的机制构造每条信号，图例、条带、状态符号与小插画按对象设计。禁止先画匿名箭头再填依赖。优先横跨双栏，先实测浮动体和图注，缺少空位时先在授权源稿副本试排。不要覆盖原文。

在 start 后用 `python3 "$P" figures issue --desk "$D" --spec request.json`。路径使用绝对路径。工作台把永久计划和回执放在 D/issue，沿用 workflow_guard。每次请求都有 stage。

1. plan 给出 task、figure、author、reviewers（按原文审阅、科学盲读、美术盲读排序的三个独立身份）、authorization、source（原文 PDF）、blank（已获准的留空排版 PDF）、page（从 1 起）、roi_pt（左上原点的四个边坐标）、destination（新目录）。survey 记录版心与图位。确认原稿、题注和正文后再提交。原文读者先依据原文独立写 source_inventory。
2. mechanism 的 file 为 v1 机制。每个 source_anchors 项额外给出 page、quote，对应 pN.txt 的连续原文。作者和原文读者分别使用冻结的 D/issue/mechanism.json 写机制审阅。blueprint 的 file 为含 explanation 的 v2 蓝图，指向冻结机制。每个 node_bindings 的第一个 scene_id 是组合后的局部名加下划线加 scope 名。每条依赖同名正向 connector。先按证据设计两种不同结构，选择后为局部留出空间，概念插画的槽名用 objects 的键，parent 为组合后的 scope。精确对象用原生图元。
3. canvas 给 begin 为 true。按上文 direct、原生小稿、宿主内置 image_gen、mount、study、revise、paint 在同一工作台制作。为每个动作、条件、保留、排除与终点设置 scope，嵌套由几何推导。study 根部的 ports 按依赖 ID 写，例如 `{"transfer":{"exit":"S.0.25","enter":"N.0.75","via":{"y":0.45},"ink":"ink"}}`。省略时从东到西自动寻路。循环显式写 logic 的 inputs 和 outputs。全部正文由 lettering.body 统一，结构标题用 hb 和 lettering.title。字号默认从论文推导。普通有向方法草稿同样绑定字样，不能用穿字线表达删除。精确图形、图表和公式另按其证据与学科约定设计。避免以两行大小字代替操作。概念整图层装入后底稿只在撤图预览出现。
4. canvas 给 edition 和 prepare 为 true。只将冻结 PNG 发给两个隔离读者。各写 reviewer、image_sha256、reading、issues 数组。seal 的 files 给两份首读路径。确认两人均已封存，再提供原文与印刷校样。审阅人自己写 reviewer、status、image_sha256、source_sha256、seal（指向 D/issue/blind.json 的 path 和 sha256）、response、source_findings（每项 page、quote、observation）及 observations。作者自己也填写上述自查。修订后给新 edition 和 revision_reason，再做知情复审，informed_revision 为 true。不得重用旧图签字。退回意见与原版一起保留。
5. approved_figures 重建核准版本的 SVG、PDF、PNG、工作台材料和审稿包。patch 仅用签收的文件在计划图位上增量回填。两阶段先用 prepare 查看实际结果，复核后用 submit_only 为 true 交回自查。审计人独立执行 audit-preservation，--source 用已批准的留空排版稿，--out-dir 放在 destination **之外**的新目录。交付目录只装计划列出的签收文件。release 的 audit 指向该独立目录中的 preservation.json。再执行 `python3 paper.py guard --plan "$D/issue/plan.json" verify-release`。须保留整个工作台、原文与审计材料供原地复验。

提交自查和独立审阅时给 stage、reviewer、proof（实际证据文件）。画布 proof 须另附完整 scores。每项观察用计划的 required_checks 或 reviewer_checks 里的键。确定性步骤的 observations 写在请求内。机制独审与所有画布审稿的 observations 由审稿人直接写进 proof。先作者自查，然后逐人独立提交。命令成功只表明本次操作成功，state 为 passed 才可推进。原始 PDF 小工具和独立草稿无签发权限。缺独立审阅时保留待审状态。

局部物件与动作。每个 variant 或 motif 的 bodies 是任意命名的物件集合。各项 at=[x,y,w,h] 是局部真实轮廓界限，marks 用相对坐标绘制，或用 use 引用同级 symbols 的原生笔画。由作者给 owner 填科学节点名，用 transfers 的 from、to 连接物件端口（名称.E 等），附 action 和该节点的 anchor。关系自动进入逐步读图。重复物件用同形追踪，多个输入在操作处汇合。仅在正文允许时画权重、方向与维数，未知者用符号。让读者比较遮字稿和去插画稿，只有确实改变辨认结果的外观才保留。direct 交给宿主的请求只含匿名可撤主体，改稿从新 desk 发起并在原尺寸比较。

按论文证据设计跨框对照。references 在 contrasts 和各模块 sketches 中列出各个节点实际进出边及证据。分叉可能是并行或互斥，汇合也不必然是相加，必须按原文解释。作者先选一条原文实例或符号推演，给出输入中可辨认的值、哪些字段保持、哪个操作改变哪个字段、改变如何到达结果。没有实测值时保留符号。按真实可读尺寸给关键分支留空间。多余的图标让位于读者能独立核对的操作。原文已有条件和终点时主动追踪到终点，不要求用户逐框指出。

在任一 module 的 witnesses 中按对象 ID 定义 question 与 fields。fields[字段名][状态名] 包含 source=[页码,逐字原句]、w、h、marks。用 ["witness",模块名,对象ID,字段名,状态名,x,y] 在任意局部重复放置原生图元；同一状态只定义一次，不用任意覆盖。按稿件重新设计坐标和造型。工作台用实际落点生成逐字段读图，将同值复用与状态改变分开列入 editorial。符号按原文解释，位置与颜色均不能暗示未经证实的现场数据。交付前在去图标校样中复述对照，发现同组内别的框同样读不懂时一起修订。
