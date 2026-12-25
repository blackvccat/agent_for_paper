# 混合绘图管线（Hybrid T2I + SVG）

所有论文图都禁用仅供分区的横线、竖线、短划、单边线、虚线和细条。先把同一组内容放入完整闭合框，已有清楚外框时用留白和对齐。不要把每个标签单独装框。检查组间、列头、卡内、图例、底部说明和自动生成的装饰。保留表示真实数据流、坐标、误差、公式和对象特征的线。若移去线只影响分区，就删去它。原稿有同类问题时也要复核，保护科学信息。

所有学科的方法图、混合图的方法部分及修订稿都先分流。科学层沿用[视觉原语与四项检查](method-quality.md)，插画层只补足原文认可的对象外观。以下命令在仓库根目录执行。使用新目录防止误覆盖。

## 画前计划与自动分流

在《视觉原语映射表》增加素材类别、素材 ID、槽位与原文依据。普通工作台在每个 `logic[图号].primitive_map[框ID]` 填 `asset_kind`，需生成时再填 `material` 指向同名匿名委托。脚本根据结构化类别路由，不把论文正文送给模型。旧记录只有 material 时按概念图元处理，无素材默认按原生算子处理。复审要排查漏标。复杂外观未挂载会产生 method_gaps，禁止 paint。

|对象|执行路径|
|---|---|
|文字、公式、维度、边框、逻辑门、实际数据、箭头、矩阵网格、Token、掩码、Prompt 槽、拓扑与时间轴|原生 SVG。变量和实例同位。数学优先用工作台原生排版并保留源式。|
|复杂概念、自定义 Agent、多模态输入、装置、领域示意及需要丰富表现的具象主体|必须使用内置 image_gen。只委托可移除的外观，保持状态、几何和数据依赖可独立验证。|
|照片、截图、实验影像、准确复现对象|source_only，回到原始证据和保真流程。不得生成替代、描摹实证或声称混入位图的成品完全矢量化。|

完整类别见 module.json 的 hybrid_pipeline。无合适具象对象时走纯矢量路径，注明理由，禁止增加装饰凑数。若必要的生图工具不可用，保留原生结构校样和待完成清单，不能冒充已执行。

## 四阶段与目录

1. **图像委托**。A 模式用 `1_visual_draft.png` 比较构图、物件关系和隐喻，只保留分离的外观。B 模式推荐用 `1_icon_sheet.png` 在同一画布生成 4–8 个不同主题，按行从左至右，留白隔离，统一描边、透视和色温。独立命令 auto 在 1–3 个时选 A，4–8 个时选 B。更多按兼容风格拆批。锁定论文低饱和 Hex 色板，保留深墨，提示词自动追加以下固定约束。

   `flat 2D academic vector illustration style, pure white background, uniform clean dark charcoal outline, solid muted pastel fills, high legibility at small size, strictly no 3D, no gradients, no drop shadows, no text`

   宿主只把 `image_requests[].arguments` 交给内置 image_gen，不发源文、路径、身份信息、精确文字或数值。生成后看原图，审查主题、尺寸、构图、间隔、残字、缺损、水印和风格。失败的图元须重新生成或在原生结构上返修。
2. **分割与清洗**。保留原件。B 默认按网格裁切，偏位可指定窗口。A 必须提供逐物件独立归一化裁框。依次中值去噪、边缘白底连通域抠图、裁白边、映射固定色板、追踪闭合轮廓。输出 `2_assets/<ID>.png` 无损透明校样和同名路径 SVG。纸白内部细节可保留。每件复核孔洞、细线、外缘和缩印清晰度。复杂照片、重叠对象、纹理和模糊轮廓不适用。PNG 仅作为复核或明确标注的降级素材，不能冒充全矢量终稿。
3. **代码模板**。工作台用原生 marks、字形、公式、端口生成结构。独立命令接收代码生成的 SVG，按 `<rect data-slot="lens" x="28" y="40" width="60" height="48"/>` 自动校验并转为无描边无填充的 `3_template.svg`。使用绝对画布坐标、明确物理尺寸和 16∶9 viewBox。每个槽位有正宽高，允许同 ID 多次复用。禁止以整张草图为底图、截取模型排版或用图片代替文字。检查 L1/L2/L3、箭头输入端、汇流、核心锚点和样例绑定。
4. **合成与导出**。等比居中嵌入每个槽位，保留可编辑 text、独立路径与分组。保留 `4_final.pptx` 和 `4_final.svg` 作为编辑源，`4_final.pdf` 为印刷版，`4_check.json` 记录检查。独立命令另存 `4_preview.png`。PDF 用于印刷，不承诺恢复 SVG 图层。检查实印尺寸、字体与数学符号，SVG 不含栅格或外链，PDF 零栅格图像。需复杂排版时用工作台原生 TeX 输出，独立转换仅用于基础 SVG，避免 CSS、滤镜和浏览器专有特性。

## 普通工作台

沿用 `figures direct → study → mount → revise → paint`。用 appearances 或 illustrate 声明图元，同一论文的 direct 和 study 均指定同一 `hybrid_palette`。处理主请求和小稿分组请求，按 part 去重。挂载后检查 `overview` 与 `editorial.json`。新方法图的 paint 在版本目录 `hybrid/<图号>/` 另存原始图例集、路径、模板和双格式成品。历史稿按旧版本重放。精确手工 redraw 属于原生矢量层。工作台单件和局部试画可单独委托，完整 A 模式用下列独立入口。

## 独立 CLI

复制 templates/hybrid.template.json，填写已有科学图层和匿名概念，限定 2–32 个十六进制色值。每个图元用唯一英文 ID。先准备代码绘制的结构 SVG，完整示例见 templates/hybrid.structure.svg。

```sh
D=runs/hybrid-new
T=paper-figure-workflow/templates
python3 paper.py hybrid plan --spec "$T/hybrid.template.json" --run "$D"
# 宿主执行 plan.json 的 image_requests，检查返回的 PNG
python3 paper.py hybrid extract --run "$D" --image "$PNG" --inspection "$OBSERVATION"
python3 paper.py hybrid template --run "$D" --svg "$T/hybrid.structure.svg"
python3 paper.py hybrid finish --run "$D"
```

PNG 为已检查的原图路径，OBSERVATION 为真实观察。A 模式在 extract 追加 `--regions regions.json`，内容形如 `{"lens":[0.05,0.1,0.45,0.8]}`，依次为左、上、右、下，须覆盖所有生成 ID 且互不重叠。原生模式跳过 extract。独立入口与工作台使用同一描边和视觉约束。它不替代论文审阅或正式签发。

## 自检清单

- [ ] 逐项记录 native、image_gen、source_only 与科学依据。检查匿名请求、色板和强制提示词。
- [ ] 肉眼核验原件与每个分割结果。任何水印、乱码、错件、粘连、缺损或多余白边均退修。
- [ ] 撤去全部图例仍能核验科学结构。槽位完整、比例正确、无越界、无挤占、无误连。检查 SVG 活文字和可独立选择的路径。
- [ ] 对比 SVG、PDF 与印刷预览，确认字形、层次、透明边缘、卡片分组与汇流。通过去字盲审、四项结构检查和八维评分后方可进入既有签发流程。程序通过不代表视觉验收通过。
