# 论文配色和数据编码

`match-color` 从本地原稿提取取色依据，再将图表类型和科学角色解析成不透明实色。相同的输入和配置会得到相同的场景。新图采用此流程。未绑定配色的历史场景保持原渲染方式。

## 入口

```sh
python3 harness/cli.py match-color --source original.pdf --out colors.json --summary
python3 harness/cli.py match-style --source original.pdf --scene draft.json --out typed.json
python3 harness/cli.py match-color --source original.pdf --scene typed.json --out final.json --summary
python3 harness/cli.py render-scene --scene final.json --out-dir final --export-pptx --summary
```

所有场景相邻保存。命令拒绝覆盖已有场景。请将正式场景与输出放到同一目录，或使包装所需的图和配色报告与场景相邻。将 `color_profile.json` 列入 canvas 和 approved_figures 产物，正式 QA 目标使用相同文件名。审核原页、彩色及灰度渲染、图例与端点。渲染重新计算决策并验证绑定。打包检查受审报告及原稿指纹。调整图面后从调整过的草稿重新配色和会签。不要直接修复哈希。

## 取色与回退

逐页提取彩色矢量描边、填充和重复文字。忽略链接文字、近灰、单次文字和明显透明的矢量。含图片的页面还做 256 像素级整页抽样，图像票数受限，图中照片有可能贡献颜色。候选按每页限权计票保存前 24 个，页码证据每色最多列出 12 页。色相按环形距离结合频次选择。倾向用原稿的冷色组织结构，用有分离度的暖色标记重点。原稿缺少可靠配对时从主色推导对比色。明度依据所用背景进行约束。复查各色的原始含义，防止把实验结果的身份转移到无关模块。

`--mode auto` 在弱证据、仅图片或 IEEE 黑白母版下使用灰阶。可选 `--mode mono` 或 `--mode color`，无彩色情报且强制彩色时采用场景母版推导。原有素材、内部科学配色和显式保留元素需要独立检查，灰阶模式不会重绘图片。自动分类优先读取明确的数值域与中点，其次识别连线、结构图元、曲线和柱。混合图或特殊用途图优先声明 `color_intent.type` 或传入 `--type` 并核对日志。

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

- `focus_panel` 只对分组有效。与其内部节点相接的信号继承重点色，显式角色优先。重点卡、标题、图例和标签由作者标记为 `focus`。结构物和推理使用 `structure`，训练辅助为 `secondary`，主干为 `ink`。普通卡使用 `neutral`，留白用 `plain`，保留已知科学颜色用 `preserve`。保留对象要显式声明颜色。旧色板引用会先展开，再应用新配色。依赖内部隐式用色且无法可靠冻结的特殊图元会拒绝自动换色。不确定创新点时保留中性结构并报告。
- 折线、柱形和分类图分别使用 `line`、`bar`、`categorical`。在 series、bars、groups 记录和图例色样上给同一数据系列写同一字符串 `series_id`。跨图使用相同的 `color_intent.series_order` 数组，包括个别面板缺席的系列。无身份时会按位置分配并提醒复核。灰阶超过四组、彩色超过八组须先分组或改用多面板。另配直接标注、点形或线型。机制示意图内的局部数据保留原意，可给单项写 `color_role`，取值为 structure、focus、ink、muted、soft 或 preserve。
- 连续色阶使用 `color_intent.domain`，例如 [0, 100]。在每个承载数据的 box 或 bars 条目提供真实 `color_value`。需要双向色阶时再声明真实的 `center`。只改变填充，数值、位置、单位和定义域由作者提供，保留图例。单向明度递减，发散图两侧随距中点增大而加深。灰度发散、越界和无效域会被拒绝。此接口不从图像推断数据，也不替换专业领域的既定色标。

## 验收范围

颜色对比以线性化 sRGB 相对亮度计算。项目采用普通文字 4.5、线与必要标记 3 作为预筛下限。报告列出文字和数学相对父框、图例线、重点外框、主要曲线与柱形以及连接线相对候选背景的检查结果。装饰边界、局部示意图、嵌入图像、叠放、特殊原语和小尺寸抗锯齿仍需肉眼复核。不声称已覆盖所有像素、印刷设备和色觉差异。所有普通色板以实色生成，避免用透明度制造灰度。新配色的图需独立科学与视觉复核后才能回填。
