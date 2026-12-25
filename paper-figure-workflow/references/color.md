# 论文配色和数据编码

## 方法图默认印刷体系 jade-iris-v1

普通方法图、签发稿、参考小稿和插画委托共享 start 的 press.method_inks。按论文证据决定构图和模块数量。没有逐框设计时，main 用青玉绿，focus 用藕粉，普通处理用雾蓝，aside 用麦黄。重复对象固定色族。用 academic[图名].frames 显式安排物件，groups 写实际分组，auxiliary 仅列辅助依赖。已有定稿保留原线宽和坐标。新方法图按[三级视觉权重](method-quality.md)执行。新建分层卡片遵循[凸版层次](anchors.md)，L1 阶段用极浅无边底，[paper-4](interior.md) 强调与并列卡用 1.06 pt 深色线，普通操作用 0.87 pt，辅助卡用 0.72 pt，均带纸边和亮线。旧稿重放沿用旧规格。工作台用 academic[图号].groups 指定阶段，secondary_groups 指定次级分组，两者使用完整框 ID 且不可重叠。没有单独进出信号的裸标记可直接对齐。状态由文字或形状和颜色共同说明。旧稿重放不自动改色。

用原生 mark 画浅底步骤与状态，坐标和尺寸按版心规划。下例每行独立，替换示例的坐标、名称和编号。状态只在原文明确时使用。生成图标只画物件外观，使用同一色卡与白底，核对实际图像后合成。

```json
[["mark","stage",0,0,"step",14,14,"green.core","1"],
 ["mark","valid",20,0,"affirm",10,10,"positive.line"],
 ["mark","invalid",38,0,"deny",10,10,"negative.line"]]
```

只在用户指定其他方案时，从 references 到 direct 和 study 一致传入 method_style 为 imprint（白底）或 classic（同时提供下方旧版 academic 配置）。数据图、真实图像与色阶不随方法图调色。

## 备选白底印刷体系

以同一篇论文为单位先选印刷体系，再设计分组、物件、插画与路径。figures start 只参考原稿可信的重复框线，theme_fallback 表示没有可靠参考。按[普通工作台](ordinary.md#印刷配色)设定 imprint。每图一至两种彩墨，瑞士系只能选一种。各行浅底与深墨成对使用。

|体系|正文与箭头|分组底与线|可选深墨及对应浅底|
|---|---|---|---|
|monograph 专著|#1A1A1A / #4A4A4A|#F2F1EE / #C8C6C0|prussian #1D3557 / #EEF2F5，rust #9E2A2B / #F7ECEC|
|mineral 矿物色|#1F1F1F / #5A5650|#F6F4EF / #D6D1C4|slate #2C4962 / #EDF1F5，olive #556B5D / #EFF2F0，burgundy #8C2D38 / #F6ECED，ochre #A67638 / #F8F3EB|
|swiss 瑞士|#111111 / #111111|#F4F4F2 / #767676|ultramarine #1B3B6F、vermilion #B23A2E、pine #2D5A4C 三选一，底色 #FFFFFF|

以下旧版印刷体系仅在不违反方法图三级权重时适用。普通模块与重点模块同用白底 #FFFFFF。普通框墨黑实线，重点用一至两处实色描边或图形，宏观分组才用纸灰底。表中浅色仅供有语义的局部图形和表格，禁止用淡色铺满重点框模拟半透明。边框 0.75–1 pt，直角或 2–3 pt 微圆角。端口所在轮廓连续，辅助分组可细线或虚线。线型、字重和负形分层。禁止冷蓝灰模板、糖果底、霓虹渐变、透明洗色、阴影、发光及大圆角。新作折线和柱形用同篇深墨，三线表用黑白和可选纸灰表头。真实数据的固定颜色、色阶和照片不做装饰性映射。

以实尺寸 .gray.png 复读。相邻色块合并时改白底并换轮廓、线型或形状。检查去字和撤插画版中动作、状态与读序。数值对比度只供调色参考。

下列规则适用于独立的 match-color 场景。新建场景使用 color_profile.schema = 3。旧版 1、2 绑定按原算法复现。旧绑定若要修改颜色，从未绑定的布局重新生成并独立审阅。

新计划按[创新表达、配色与细节验收](art-proof.md)复核实际呈色。自动取色是起点。作者可以保留强对比和多类别鲜明颜色，但需核对语义、灰度线索和最终合成，不可用固定色库直接决定风格。

## 入口

```sh
python3 harness/cli.py match-color --source original.pdf --out colors.json --summary
python3 harness/cli.py match-style --source original.pdf --scene plate/draft.json --out plate/typed.json
python3 harness/cli.py match-color --source original.pdf --scene plate/typed.json --out plate/final.json --summary
python3 harness/cli.py render-scene --scene plate/final.json --out-dir preview --fast --summary
python3 harness/cli.py render-scene --scene plate/final.json --out-dir plate --export-pptx --summary
```

所有场景相邻保存。命令拒绝覆盖已有场景。试排输出到单独的 `preview` 目录，正式输出与最终场景一同放在 `plate` 下。将 `color_profile.json` 列入 canvas 和 approved_figures 产物，正式 QA 目标使用相同文件名。审核原页、彩色及灰度渲染、图例与端点。渲染重新计算决策并验证绑定。打包检查受审报告及原稿指纹。调整图面后从调整过的草稿重新配色和会签。不要直接修复哈希。

## 取色与回退

逐页提取彩色矢量描边、填充和页内重复文字。同一路径的同色描边与填充只算一次。筛除页外线段、近灰、明显透明的绘制、与链接框相交的文字，以及落在链接框附近的下划线和边框。`excluded` 记录匹配到的链接文字与矢量数量。检测依赖 PDF 链接注释，扁平化后的引用、跨多个链接的合并路径或页眉页脚仍须人工识别。

每页记录至多 64 个样本及框形次数、最大线宽与默认色循环特征。出现频次不足两次的颜色不作普通直接证据。未经指定的栅格或无关曲线不能独立为架构分区着色。

默认架构图优先同页重复矩形或四边形，排除无明确语义的默认循环色。没有可信参照可保持中性，无需强制凑配色比例。实际有色结构图请优先用 color_intent.regions 圈出参考图，或指定有来源说明的 accent_ref。重复矩形也可能来自柱图，需目审。OKLCH 中以实际来源色相生成，固定明度缩色度回到 sRGB 色域，灰度与对比另验。

自动模式在证据不足或 IEEE 印刷母版下选灰阶。强制 color 缺色时由母版提供起点。图像、固定色及保留元素不会被重绘。数据图保持系列身份，顺序与发散按数值域映射。

## 科学角色

架构图可给场景添加如下声明，键名换成真实对象 ID。引擎不依赖论文词语、节点编号或既有颜色。只强调蓝图中有科学依据的对象。

```json
{
  "color_intent": {
    "roles": {
      "proposed_stage": "focus_panel",
      "stage_heading": "focus",
      "update_card": "focus",
      "legend_sample": "focus",
      "output": "structure",
      "context": "plain",
      "measured_reference": "preserve"
    }
  }
}
```

- `focus_panel` 只对分组有效。顶层 `groups`、嵌套分组与显式 `parent` 均参与角色和背景判定。面板不再向线路传播重点。只将真正需要强调的模块或线路显式标记为 `focus`。结构物和推理使用 `structure`，训练辅助为 `secondary`，主干为 `ink`。普通卡使用 `neutral`，留白用 `plain`，保留已知科学颜色用 `preserve`。保留对象要显式声明颜色。旧色板引用会先展开，再应用新配色。依赖内部隐式用色且无法可靠冻结的特殊图元会拒绝自动换色。不确定创新点时保留中性结构并报告。
- 折线、柱形和分类图分别使用 `line`、`bar`、`categorical`。在 series、bars、groups 记录和图例色样上给同一数据系列写同一字符串 `series_id`。跨图使用相同的 `color_intent.series_order` 数组，包括个别面板缺席的系列。无身份时会按位置分配并提醒复核。灰阶超过四组、彩色超过八组须先分组或改用多面板。另配直接标注、点形或线型。机制示意图内的局部数据保留原意，可给单项写 `color_role`，取值为 structure、focus、ink、muted、soft 或 preserve。
- 连续色阶使用 `color_intent.domain`，例如 [0, 100]。在每个承载数据的 box 或 bars 条目提供真实 `color_value`。需要双向色阶时再声明真实的 `center`。只改变填充，数值、位置、单位和定义域由作者提供，保留图例。单向明度递减，发散图两侧随距中点增大而加深。灰度发散、越界和无效域会被拒绝。此接口不从图像推断数据，也不替换专业领域的既定色标。

## 跨面板系列与灰度复核

例如两个子图共用 `"series_order": ["control", "treatment"]`，即使柱形图只出现 treatment，也要在两张图的 `color_intent` 中保留完整顺序。使用同一原稿、母版和模式时，同一身份在折线、柱和图例上的基础色一致。将 `series_id` 写在每个数据标记上，简写的 `points` 则写在拥有它的 `mini_plot` 上。混合图没有身份时按曲线、简写曲线、柱依次分配位置编号。避免让显式名称与生成的 `index-N` 重名。

检查 `color_profile.json` 中的 `grayscale`。程序按面板收集实际的曲线和柱色，展开主题引用、保留色及短写色值，再按 CIE L* 明度排序。每对相邻颜色记录标记路径、色值和明度差 `delta_lstar`。差值小于 10 时标为 `review`，这是项目的复核提示。检查直接标签或增加可区分的冗余编码，并查看最终尺寸灰度稿。分组条带按选中与未选中的主体不透明度 0.56、0.16 估算合成色，同时检查内嵌文字对比。底部强调条与叠放区域需另看成图。

同一面板内，不同身份的定量标记同色、未声明身份的多条定量曲线同色、保留标记缺少显式颜色或图表类型会忽略已声明数据时，绑定会报告错误。重复的同系列柱可共用颜色。机制示意图中未声明身份的同色曲线仅提示复核，避免误改科学含义。

## 验收范围

颜色对比以线性化 sRGB 相对亮度计算。项目采用普通文字 4.5、线与必要标记 3 作为预筛下限。报告列出文字和数学相对父框、图例线、重点外框、主要曲线与柱形以及连接线相对候选背景的检查结果。装饰边界、局部示意图、嵌入图像、叠放、特殊原语和小尺寸抗锯齿仍需肉眼复核。不声称已覆盖所有像素、印刷设备和色觉差异。所有普通色板以实色生成，避免用透明度制造灰度。新配色的图需独立科学与视觉复核后才能回填。


## 参考与信号声明

以下为可选 color_intent 字段的结构示例。替换为实际页码、可见页左上角起算的 pt 坐标、原图色值及真实 ID。

```json
{
  "regions": [{"page": 2, "rect_pt": [30, 40, 280, 330]}],
  "accent_ref": {"page": 2, "rgb": "#536648", "basis": "再次出现的同一组件，原图图例已确认"},
  "signals": {"update_edge": "parameter_update"},
  "legend": {"update_key": "update_edge"},
  "roles": {"update_edge": "focus", "update_key": "focus"}
}
```

裁剪区只取完全落入其中的向量、文字及区域内栅格。区域内栅格在 256 像素长边缩略采样达到 12 像素可作参考。明确指定的色值必须在对应页的样本中出现。basis 的科学含义由审稿人核实。作者可借用色相作为编辑选择，禁止将整套方法的颜色直接赋义给不同子机制。重要系列用显式保留色，禁止重编码已确定的科学约定。

图例绑定仅支持 divider 和对应连线，颜色、虚实线不符会失败。为每种信号声明语义名，未声明时仅按阶段等推断。成对比较 L* 与 Machado 2009 极端红绿色觉模拟下的 CIE76，低于 10 仅提示。虚实或线宽比至少 1.25 仅为可能的冗余。不能替代真实尺寸核对图例、分叉与交叉。长度为路径几何统计，不代表注意力。prepare-proof 后将 signal_audit.json 纳入计划证据。

## 识别模板化搭配

`prepare-proof` 同步写出 `palette_review.json`。单独核查旧稿或候选稿用 `python3 harness/cli.py audit-palette --scene plate/final.json --summary`。去掉 `--summary` 可定位到具体图元。available 仅表示拿到了结果。未命中也需要独立审阅。

| 需要复核的组合 | 先检查什么 | 缺乏语义依据时 |
|---|---|---|
| 结构中同时出现两种以上 tab10 默认色、蓝青对橙棕 | 是否把相邻数据图的前两条曲线当成全稿版式 | 移除跨图借色，保留原来的数据标识 |
| 高彩度蓝紫并用，或多个彩色面板平分流程 | 每个色块是否有稳定的类别对应 | 先用标题、对齐和留白分区 |
| 多种色相承担结构说明，或过半连线着色 | 移除颜色后，主路、反馈和图例是否还能读懂 | 先建立无彩色版本，只把有依据的角色恢复为强调 |
| 唯一参考恰好是绘图库默认色 | 检查原稿页码、图例名称和取色理由 | 无法确认角色时保留中性方案 |

未绑定场景与绑定时共用图种判别逻辑，包含自动类型、连续数域和内嵌分组。诊断只观察显式指定的框、面板、运算符的填充与描边，以及连接线。数据图交给数据编码与图例检查。混合图的内嵌数据标记、图标内部、透明叠盖、文字和实际面积需看渲染结果。指示数按线路条数，长度另见 signal_audit。明度相近的线路仍须靠实虚、线宽、符号和标签区分。

这些数字是可回归的工作流启发式。OKLCH 彩度达到 0.045 计作有色结构，达到 0.14 计作高彩度。浅填充取 sRGB 三通道均不低于 155 且彩度至少 0.012。三组色相需彼此至少相隔 50°。接近阈值的画面仍需目审。这些线索不能判定创作来源，也不能当作出版标准。

证据边界见 [PaperBanana 开源复现的 ACL 模板](https://github.com/llmsresearch/paperbanana/blob/main/data/guidelines/acl/methodology_style_guide.md)与[同一实现的 IEEE 模板](https://github.com/llmsresearch/paperbanana/blob/main/data/guidelines/ieee/methodology_style_guide.md)。前者明确推荐浅色分区与冷暖分工，后者优先灰阶，二者只说明工具预设存在差异。[HTTP Archive 对紫色网页的分析](https://almanac.httparchive.org/en/2025/generative-ai)包含前端框架影响，无法外推为科研图的生成频率。可读性检查参照 [Nature 制图指南](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/)。

一项[海报配色研究](https://onlinelibrary.wiley.com/doi/full/10.1002/col.22912)对比了各 120 张 AI 与人类设计的海报。橙、青等颜色在两组中都出现，单色频数无法说明两种颜色成对出现的概率。海报与科研架构图属于不同样本。

## 颜色与解释同步设计

先分清身份、阶段、数值或普通强调。允许有语义的多色和清楚的纯色，不用统一降饱和度或全图灰化来消除模板感。多个任务可复用同一角色色到相应端口、标签和输出，按[图例规则](legend-policy.md)核对样线、直标、色阶与原语言。警告需回到实际阅读条件判断。

## Clean Academic Diagram 旧版 classic

用户采用此风格时在普通 study 或 revise 输入中按图提供 academic。外层 groups 为有圆角的浅底虚线，逻辑卡为实线，frames 以实际物件全名分配色族，嵌套的 _in_ 子件默认沿用父件色族。并列科学节点若视觉上位于同一组也分配同族。用户指定主题时该约定优先于默认两墨。用深灰文字与描边，不把深灰用作整卡底。数据及授权实拍素材不重新着色，不给真实数据制造新样本或假深度。

```json
{"academic":{"F2":{"default":"sky","frames":{"map_a":"green","map_a_in_op":"green","map_b":"accent"},"groups":["map_a"],"auxiliary":["loss_edge"],"depth":true}}}
```

按原文划分输入、输出、复用、并行与辅助信号。主路实线，auxiliary 为实际依赖 ID 的虚线。不要为凑色而改变信号含义。分组按论文组织，方案不绑定结构或方向。green、yellow、sand、blue、sky、pink、rose、slate 各有 .outer 与 .core。accent 只留给少数关键操作。白纸、深灰文字和标记为中性例外。以 editorial_color.ACADEMIC 为色源。概念图标通过 redraw 原生勾画，拒绝带入非色卡纹理。照片与热图保留证据色，使用中性边界。阴影仅在卡片和图像下方以低透明度渐变层表现，禁止模糊线框与数据。

用 ["stack",名称,x,y,正面宽,正面高,水平错位,垂直错位,层数,"blue.core","slate.outer","blue.outer"] 画确有层次的立体物件。层数来自证据或图注明示的示意，堆叠整体包围盒包含向右与向上的错位。层数没有科学意义时单层即可。校样复查实际色值、重叠、线型、文字与灰度稿。

### 多色卡分层回填

每组主色生成一版。将 CSV 按卡号与原始色序整理，调用 layered_washes(cards, anchor) 以 layer-v1/卡号为种子取四组辅助色，依次生成四种大框浅底和四种内部卡面混色。相同角色复用同色，跨版只替换色值。将混色并入 card_rgb，写入每个 card_fills，导出每版 palette.json。L1 和 L3 不投影。允许投影的原生工作台仅在 L2 矩形卡使用右下短阴影，保留四层透明矢量面。查看灰度和双栏印刷尺寸，端口不能被投影遮盖。若正文墨色对卡面低于 4.5∶1，换用整套中的深色重新测量。原图位只有单栏时，保留原尺寸回填校样，另附通栏预览，注明页面尺寸变化并核对正文、行号、链接和未修改页。
