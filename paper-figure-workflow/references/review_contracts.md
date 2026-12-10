# 箭头语义与全面美化验收契约（v1）

用于 Step 2、3.5、4。门禁验证覆盖和证据身份；独立审阅人判断看图是否真能理解、前后是否真有收益。几何 PASS 不等于语义或美学 PASS。

## 逐箭头语义

每个 scene connector 的 `semantics` 包含：`source_object`、`target_object`（真实对象 ID）、`action`、`signal`、`phase`（training/inference/both/schematic）、`source_locator`。双头箭头补 `reverse_action`。

几何端点与真实对象不同，或直接接 group_panel 时，分别填写 `from_container_reason` / `to_container_reason`，并通过 `label_id` 指向**成图实际可见**的 text/math 关系标签。真实对象必须属于所接容器。优先改为直接连接具体模块，不得用容器代理掩盖 Update θ → Shared backbone θ 的实际关系。没有歧义的普通前向线可不加文字标签，但仍必须有逐箭头审阅记录。

使用 `semantic_review.template.json`。作者自检和 science-blind-reader 分别生成自己的报告，绑定 `final_scene`、`final_figure`；每个引用均为 `{path, sha256}`，内部相对路径相对于报告本身。

独立审阅先仅看图填写 `blind_read_summary`，逐箭头记录 `id`、`read_source`、`read_target`、`read_action`、`read_signal`、`phase`、`visual_evidence`，双向补 `read_reverse_action`；随后对照原文填写 `source_verification`、`matches_source`。端点、动作或阶段含糊使 `unambiguous=false`，不得签 pass。审阅记录应先保存图面读取内容再读契约，不能先抄元数据再声称盲读。

## 完整美化盘点与统一生图

1. 将通过几何检查的骨架另存 `baseline.scene.json` 和同尺寸 `before.png`，后续禁止覆盖。执行：

   `python3 harness/cli.py plan-beautification --scene BASELINE --out INVENTORY.json`

2. 自动清单覆盖全部分组、框体、图标、张量、编码器、机理/定量图元；箭头端点或语义端点使用的独立文字/公式模块也纳入盘点；其他标签、公式和辅助分隔符继续保留原生矢量。逐项决策 `retain/redraw/remove`，新增候选用新 ID 添加 `add` 行；每行写 `reason`、`semantic_purpose`。`retain` 不能掩盖改动了位置、样式或素材的元素；这类项目应列为 `redraw`。新增/删除的对象集合也须匹配 final scene。`candidate_additions` 中每个候选填写唯一 id、decision=implement/decline 及 reason；implement 必须对应已落地的 add/redraw 行。涉及辅助标签或拓扑变化仍适用原事实与几何审计。
3. 全图检查哪些纯文字模块缺乏可识别实体表达、哪些旧图标需要重画、哪些局部视觉元素值得新增；候选必须解决，不能只扫描已有 asset_slot。无需修改的项目给出特定理由，不能泛填“无需美化”。
4. `style_contract` 固定唯一 `id`、`palette`、`linework`、`corners`、`rendering`。每项新增/重画语义图标用内置生图模型生成或编辑；`generations` 逐项记录 `id`、`provider=builtin_image_gen`、`operation=generate/edit`、`style_id`、完整 `prompt`、最终 `asset` 与 `preparation_report` 的路径哈希。编辑旧图标还需 `reference_image` 路径哈希。模块边框、数学和数据图等原生结构可直接矢量优化，无需把结构或文字栅格化。
5. `prepare-asset` 报告必须对应最终 PNG 哈希与最终槽位 bbox；门禁按实际像素和最终 contain/stretch 尺寸重算 ≥300 DPI。资产嵌入对应 image 槽，parent 准确，所有科学文字/连线仍为矢量。

## 前后对照与收益判定

使用 `visual_review.template.json`，纳入完整 `inventory`、`generations`，并绑定 `baseline_scene`、`before_figure`、`final_scene`、`final_figure`。

`python3 harness/cli.py compare-beautification --before before.png --after figure.png --output before_after.png`

工具不缩放输入：输出尺寸是 `(2×原宽+24, 原高+32)`，左右分别 BEFORE/AFTER。两幅图 canvas_pt 与像素尺寸均须一致。引用 `comparison` 的路径和哈希。门禁解码 PNG、检查完整性与 CRC，并逐像素核对左右区域确实包含绑定的前后原图；空白或损坏的替代图不能通过。

`comparisons` 必须包含 `overview` 和每个新增/重画/删除 ID，各项写 `before_observation`、`after_observation`、`benefit`、`result=improved/preserved`。全图有变化时 overview 必须判 improved；若未见实际收益、读图负担增加或局部质量下降，退回盘点/布局阶段。审阅人亲看整图及各改动位置，可导出局部裁切以验证细节；`panel_assessments` 覆盖前后所有 group ID，写 observation 并确认 `no_regression=true`，无面板时评估 overview。`inspected` 包含 before、after、comparison、print_size。

**不以次数或图标数量充当完成证明。** 仅一处变化时必须写 `limited_change_justification`，说明所有其他候选已逐项解决、为何这处足以满足本图需求；独立视觉审阅人依据完整清单和整图对照另作判断，不能照抄作者结论。存在其他需要美化的位置、理由笼统或整体收益不足时必须 fail/reopen。也不能为了通过强行凑第二个图标。

生图仅在 `exemption.kind=pure_quantitative_or_math/imagegen_unavailable` 且有具体 reason 时豁免；能力或额度失败另附工具失败证据。豁免不免除完整盘点、同尺度对照和独立判断，不得用“没有规划槽位”作为豁免理由。

## 门禁接线与版本

新 Plan 设置 `figure_review_contract_version: 1`；canvas step 声明 `figure_reviews: [{figure_id, scene, figure, baseline_scene, before_figure}]`，scene 与最终 PNG 必须也是该 step 输出。每个未阻塞图号须有唯一契约，所有科学 scene 输出都须受审或逐字节复制自已审 scene。正式 figures 与 editable_sources 中的最终图/编辑源哈希须来自已签收版本，不能在交付步骤混入另一张图。required_checks 包含 connector_semantics、visual_inventory、beautification_comparison、icon_enrichment，角色分工见 plan.template.json。

该 step 的作者 self-check 及独立签收报告都补充顶层字段：

```json
{
  "figure_reviews": [{
    "scene": "../scratch/figure-1/scene.json",
    "figure": "../scratch/figure-1/figure.png",
    "semantic_review": "../scratch/reviews/semantic-author-or-reader.json",
    "visual_review": "../scratch/reviews/visual-author-or-reviewer.json"
  }]
}
```

这些路径相对 Plan 目录，必须匹配其 scene/figure 契约。science 角色仅需 semantic_review，visual 角色仅需 visual_review；作者需要两者。各报告中的 reviewer 必须匹配本次签收身份，semantic_review/visual_review 文件本身也必须在相应 check 的 evidence 中登记路径、SHA256及观察摘要，避免签收后替换其内容。所有报告和基线保存在当前 attempt 的独立路径，重试不得覆盖旧签收证据；正式 QA 交付最终科学/视觉报告和前后对照。

可预检完整证据：

`python3 harness/cli.py check-figure-review --scene SCENE --figure FINAL.png --reviewer ROLE --semantic-review SEMANTIC.json --visual-review VISUAL.json`

finish、review 和 release 会重新校验当前证据。修改最终 scene、PNG、基线、对照或生成素材后必须重出报告与会签。旧计划可继续读取；继续编辑旧任务时需 amend、刷新规则哈希并启用新版契约。历史成稿不会被此次维护改写。
