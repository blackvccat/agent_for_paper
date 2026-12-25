# 机制完整性、逐箭头语义与艺术设计验收契约（v2）

方法图先封存首读。核对原文时逐图填写[八维评分](method-quality.md)的 scores。每位读者每项独立达到 8 分及以上才可通过。图内全部文字实印须严格小于原文正文。保留原有证据和否决条件。

用于 Step 2、3.5、4。门禁验证覆盖和证据身份；独立审阅人判断看图是否真能理解、前后是否真有收益。几何 PASS 不等于语义或美学 PASS。

## 原文先行的机制契约与先后门禁

每图有三个独立步骤，不能合并成一个先画后审的步骤：

1. `mechanism_reviews: [{figure_id, mechanism}]`，输出无坐标图级 `mechanism.json`（由证据决定规模，保持图级抽象）。required checks 至少包含 `source_reconstruction / mechanism_completeness / dependency_coverage`，必须由独立原文审阅人签收（可与作者同步并行启动，先读原文保存 完整原文义务清单）。
2. `blueprint_contracts: [{figure_id, mechanism, blueprint}]`，依赖上一步通过。required checks 至少包含 `semantic_layout / art_direction / visual_slot_reservation`；`workflow_profile: "fast"` 下允许 `deterministic_gate: true`（由 `check-blueprint` 确定性门禁通过，最终艺术质量在 Step 4 由独立视觉审阅人对着实测渲染图签收），`strict` 模式保留独立设计审阅人。
3. `figure_reviews: [{figure_id, mechanism, blueprint, scene, figure, baseline_scene, before_figure}]`，依赖蓝图通过。科学角色增加 `mechanism_completeness / dependency_coverage`，视觉角色增加 `art_direction / visual_slot_fulfillment`，两路独立审阅强制并行执行；必须有至少两位非作者，科学检查与视觉检查分别由不同审阅人完整覆盖。

方法图的蓝图和画布步骤还必须逐项提交[结构检查证据](method-quality.md)。作者覆盖 `model_anchor`、`port_convergence`、`frame_hierarchy`、`example_binding`。科学读者核查锚点、端口与实例，视觉读者核查端口与层级。两位读者都核查端口，分别关注科学含义和实际落点。无具体样例时写明对原文及成图的核查结果，不能省去检查记录。

Plan 模板已经包含这些步骤和审阅角色。`begin` 校验依赖步骤的当前证据及会签；伪造一个不依赖机制步骤的蓝图会在 `check-plan` 失败。

机制文件包含：原始 `sources` 路径/哈希；带原文位置及事实陈述的 `source_anchors`；`nodes`（含 kind、critical 与来源）；`dependencies`（真实起终点、action、signal、phase、critical 与来源）；按论文贡献组织的 `contributions` 和顺序完整的 `required_paths`。所有关键节点与依赖必须位于贡献路径中，阶段不可混用。`unresolved_questions` 非空不得进入布局。该文件禁止 bbox、canvas、font_size 等布局键。定量图也须记录来源、处理与绘图范围依赖，按实际证据确定复杂度，不照搬神经网络结构。

机制作者和独立审阅人各自保存 `source_inventory`，其中 `basis=source_before_author_graph`，绑定原始资料；每个 `obligations` 项有 id、kind=node/dependency/path、description、source_locator。独立人先保存自己的清单，之后才获作者机制文件；不能复制作者节点清单冒充独立查漏。

`mechanism_review` 绑定机制与本人原文清单。`source_coverage` 必须覆盖清单每项并映射 node_ids/dependency_ids/path_ids；一条依赖不能只映射到一个名字就算完成。必要机制不得用 out_of_scope 排除；真正不属于本图范围的内容写 exclusion_reason 和 changes_figure_claim=false，独立审阅须核对其真实性。`missing_logic / unsupported_logic / unresolved_questions` 均为空才可 pass。源码清单的穷尽性与排除理由的科学有效性由审阅人判断，工具不具备自动读懂论文的能力。

作者 self-check 与独立报告补充：

```json
{"mechanism_reviews": [{"mechanism": "../scratch/figure-1/mechanism.json", "review": "../scratch/reviews/mechanism-ROLE.json"}]}
```

review 文件自身须出现在 checks.evidence 路径/哈希中，身份与签收角色一致，原始 sources 必须是 Plan 的受保护证据。可运行 `check-mechanism --mechanism M.json --review R.json --reviewer ROLE` 单独验收。

## 布局前的视觉规划与最终依赖落实

蓝图 `schema_version=2` 绑定机制哈希。`node_bindings` 完整映射所有科学节点至计划 scene IDs；`dependency_bindings` 完整映射所有科学依赖，id 与机制依赖一致：
- representation=connector：connector_ids 按顺序形成从科学源节点到真实目标节点的有向路径，不能用只有名字的孤立公式代替连通关系。默认按 forward 遍历；双头箭头的反向依赖使用等长 `connector_directions: ["reverse"]`（多段可逐段 forward/reverse），要求原 connector 有 bidirectional=true 及 reverse_action。两个方向都必须分别有原文依赖绑定，不能偷增一个无科学来源的反向关系，也不必画两条贴脸单向线。
- representation=internal_operation：必须指定真实可见 container_id 与可见 text/math label_ids；源、目标和操作标签都在该计算容器内，由图面表达运算关系。独立审阅须确认公式/操作能读出该依赖，不能仅靠元数据 reason 补全。

蓝图的 art_direction 包含 visual_thesis、全部 focus_contribution_ids、reading_order、layout_rationale、hierarchy、negative_space、style_id、palette_reason。visual_treatments 对每个科学节点决定 asset_slot / native_schematic / text 并写具体理由。核心贡献的路径不可全部是文字框；需要原生示意时使用张量、算子、结构、机理图、数学或数据表达，避免全图同质卡片。

asset_slots 在精绘前预留 id、parent、min_size_pt、semantic_subject、purpose、mechanism_node_ids、style_id（可附参考 `bbox_pt`；若需死锁像素坐标可显式设 `lock_bbox: true`）。图面实际 bbox 必须属于同一 `parent`、满足 `≥ min_size_pt`，且 `asset_slot.semantic_subject` 与蓝图一致；允许在 Step 3 精绘微调中于同一父容器内平移或适度放大，无需因微调坐标而返工蓝图。原生骨架可暂用 icon/box 占位；最终会签时所有保留的生图槽必须落实为 image 并通过原有生成溯源与 ≥300 DPI 检查。改父模块或缩小到低于 `min_size_pt` 须修改蓝图并失效下游，不能挤占科学文字或删依赖。若内置生图能力不可用，先保留工具失败证据，再把蓝图对应视觉选择改为有信息意义的原生示意并 amend/重会签，不能让未实现占位图进入最终交付。

scene 增加绑定（每个 ref 内含 path 与 sha256，路径相对 scene）：

```json
{"scientific_contract": {"version": 2, "mechanism": {"path":"mechanism.json","sha256":"ACTUAL"}, "blueprint": {"path":"blueprint.json","sha256":"ACTUAL"}}}
```

`render-scene` 对已声明的 v2 契约先核对机制、蓝图和实际依赖落实；`check-figure-review` 及 Plan 的 finish/review/release 均重新核查最终版本。最终科学报告还须绑定 mechanism、本人的 source_inventory 和 source_coverage；mechanism_coverage、dependency_coverage、path_readback 分别覆盖每个节点、依赖及完整贡献路径，逐项写 visual_evidence、source_verification、complete=true。与作者清单对得上仍不免除从原文独立发现漏项。

最终视觉报告绑定 blueprint，增加 art_assessments，逐项审 composition、hierarchy、mechanism_visuals、icon_integration、print_readability，写 observation、evidence、acceptable；visual_treatment_review 覆盖每个机制，独立判断 adequate。几何零违规、颜色统一、一张漂亮图标都不能代替整图层级和机制表达的艺术判断。

## 逐箭头语义

每个 scene connector 的 `semantics` 包含：`source_object`、`target_object`（真实对象 ID）、`action`、`signal`、`phase`（training/inference/both/schematic）、`source_locator`。双头箭头补 `reverse_action`。

几何端点与真实对象不同，或直接接 group_panel 时，分别填写 `from_container_reason` / `to_container_reason`，并通过 `label_id` 指向**成图实际可见**的 text/math 关系标签。真实对象必须属于所接容器。优先改为直接连接具体模块，不得用容器代理掩盖 Update θ → Shared backbone θ 的实际关系。没有歧义的普通前向线可不加文字标签，但仍必须有逐箭头审阅记录。

使用 `semantic_review.template.json`。作者自检和 science-blind-reader 分别生成自己的报告，绑定 `final_scene`、`final_figure`；每个引用均为 `{path, sha256}`，内部相对路径相对于报告本身。

独立审阅先仅看图填写 `blind_read_summary`，逐箭头记录 `id`、`read_source`、`read_target`、`read_action`、`read_signal`、`phase`、`visual_evidence`，双向补 `read_reverse_action`；随后对照原文填写 `source_verification`、`matches_source`。端点、动作或阶段含糊使 `unambiguous=false`，不得签 pass。审阅记录应先保存图面读取内容再读契约，不能先抄元数据再声称盲读。

新增或修订连线时另保存逐线人工接触/归属表：每个 connector 的可见起端、终端、信号读取、交叉判读、与框边分离情况、局部证据和是否可接受。报告必须覆盖全部连接，机器测得零间隙不替代人工观察。外接矩形锚点合法但实际轮廓悬空、仅有同色多条线而无法分辨信号、或扩大 bbox 隐藏缺陷，均不得签收。几何工具生成的全端点巡检图与最终 PNG 同版绑定；旧的六格 micro_crops 继续检查密集局部，不能替代全端点证据。

新 scene/template 使用 `connector_review_contract: 1`；所有 v2 科学成图均强制执行此专项，删除该字段不能豁免。对应视觉报告的 `connector_inspection_manifest` 是 `{path,sha256}`，引用当前 `geometry_audit.json`；工具核对其中 `scene_sha256`、`artifact_sha256["figure.png"]`、全部 `endpoint_contacts` 的 connector/from/to 覆盖和结果。`micro_crops.png` 在原有密集局部外追加全部端点250%网格，每端 `crop_index` 可定位。`connector_readback` 每条含 `id`、`source_contact`（写出 from 对象 ID）、`target_contact`（写出 to 对象 ID）、`signal_ownership`、`crossing_readback`、`frame_separation`、`acceptable`、`local_png:{path,sha256}`；局部图须与当前 manifest 的 micro 图绑定。五项文字须为具体观察，不能只写 PASS。该门禁验证覆盖和证据身份，不证明实际看图或审美判断正确。

完整作者 bundle 仍可直接使用 `check-figure-review`。独立单角色预检须提供 `--plan PLAN --step STEP --role ROLE`，由 Plan 限定检查范围；`--checks` 只能在对应角色允许的范围内选择。最后仍由 `workflow_guard review` 按同一 Plan 重新核查，禁止把另一角色的报告冒充自己的报告。

执行时只重建发生变化的证据。可复用的原文与素材须保持历史身份、完整路径与哈希；不得重新命名 reviewer、改写先读顺序或复制历史 PASS 作为本轮独立结论。哈希及 ID 枚举可由脚本填充，人工观察与通过判断必须由当前审阅人独立完成。

## 完整表达盘点与可选概念素材

1. 将通过几何检查的骨架另存 `baseline.scene.json` 和同尺寸 `before.png`，后续禁止覆盖。执行：

   `python3 harness/cli.py plan-beautification --scene BASELINE --out INVENTORY.json`

2. 自动清单覆盖全部分组、框体、图标、张量、编码器、机理/定量图元；箭头端点或语义端点使用的独立文字/公式模块也纳入盘点；标签、公式和有科学含义的符号保留原生矢量。移除纯分区横竖线，用闭合框或留白组织内容。逐项决策 `retain/redraw/remove`，新增候选用新 ID 添加 `add` 行；每行写 `reason`、`semantic_purpose`。`retain` 不能掩盖改动了位置、样式或素材的元素；这类项目应列为 `redraw`。新增/删除的对象集合也须匹配 final scene。`candidate_additions` 中每个候选填写唯一 id、decision=implement/decline 及 reason；implement 必须对应已落地的 add/redraw 行。涉及辅助标签或拓扑变化仍适用原事实与几何审计。
3. 全图检查哪些纯文字模块缺乏可识别实体表达、哪些旧图标需要重画、哪些局部视觉元素值得新增；候选必须解决，不能只扫描已有 asset_slot。无需修改的项目给出特定理由，不能泛填“无需美化”。
4. 新蓝图按[素材边界](asset-policy.md)保留原件及生成溯源。只有实际生成的概念槽需要生成证明和统一的 style_contract，原生插图、直标、图例无需伪造生成记录。
5. 概念素材的 prepare-asset 报告须对应正式 PNG 与最终槽位，contain 等比放置，按实际像素重算 ≥300 DPI。原件按来源身份复查。

## 前后对照与收益判定

使用 `visual_review.template.json`，纳入完整 `inventory`、`generations`，并绑定 `baseline_scene`、`before_figure`、`final_scene`、`final_figure`。

`python3 harness/cli.py compare-beautification --before before.png --after figure.png --output before_after.png`

工具不缩放输入：输出尺寸是 `(2×原宽+24, 原高+32)`，左右分别 BEFORE/AFTER。两幅图 canvas_pt 与像素尺寸均须一致。引用 `comparison` 的路径和哈希。门禁解码 PNG、检查完整性与 CRC，并逐像素核对左右区域确实包含绑定的前后原图；空白或损坏的替代图不能通过。

`comparisons` 必须包含 `overview` 和每个新增/重画/删除 ID，各项写 `before_observation`、`after_observation`、`benefit`、`result=improved/preserved`。全图有变化时 overview 必须判 improved；若未见实际收益、读图负担增加或局部质量下降，退回盘点/布局阶段。审阅人亲看整图及各改动位置，可导出局部裁切以验证细节；`panel_assessments` 覆盖前后所有 group ID，写 observation 并确认 `no_regression=true`，无面板时评估 overview。`inspected` 包含 before、after、comparison、print_size。

**不以次数或图标数量充当完成证明。** 仅一处变化时必须写 `limited_change_justification`，说明所有其他候选已逐项解决、为何这处足以满足本图需求；独立视觉审阅人依据完整清单和整图对照另作判断，不能照抄作者结论。存在其他需要美化的位置、理由笼统或整体收益不足时必须 fail/reopen。也不能为了通过强行凑第二个图标。

新建任务采用 [explanation v1](method-design.md)，完整图例与素材分类一并绑定。旧版生图豁免只用于旧稿回查。原生方案允许无生成，仍实施全图盘点、同尺度对照和独立判断。

## 门禁接线与版本

新 Plan 设置 `figure_review_contract_version: 2`，按本文开头三阶段接线；scene 与最终 PNG 必须也是该 step 输出。每个未阻塞图号须有唯一契约，所有科学 scene 输出都须受审或逐字节复制自已审 scene。正式 figures 与 editable_sources 中的最终图/编辑源哈希须来自已签收版本，不能在交付步骤混入另一张图。保留原有 connector_semantics、visual_inventory、beautification_comparison、icon_enrichment，并增加机制完整性与整图艺术检查，角色分工见 plan.template.json。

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

finish、review 和 release 会重新校验当前证据。机制、蓝图和最终 scene 必须对应 Plan 同一 figure_id；正式机制/蓝图必须逐字节复制自已审版本，正式 scene 还要按交付目录中的实际位置重验科学引用，不能只检 scratch 而放过交付副本。修改机制或蓝图须 amend 并失效全部受影响下游；修改最终 scene、PNG、基线、对照或生成素材后必须重出报告与会签。v1 读取能力只用于历史/兼容场景；当前工作流的新建或继续编辑任务必须 amend、刷新规则哈希并启用 v2，不能降级绕过缺失逻辑门禁。历史论文和成稿不由维护过程自动改写。

最终 `publication_flat` 科学图的 Stage 外包络、反向回退 ≤12 pt、每线穿叉 ≤4 为硬上限；scene 只能设置更严阈值，不能关闭或放宽。打包必须重验当前规则、已签 canvas 及其依赖的真实回执/产物后才写入交付目录；多图 QA 分开保存，不能互相覆盖。


## v3.8 稿件和实物核对

草稿采用 144 DPI。正式审阅只接受完整 300 DPI 证据，`figure.png`、`geometry_audit.json` 和图形文件须来自同一渲染目录。场景文件可与证据目录分开。请在签名前运行 `verify-render`。图像资产变动、配色与排版引用不同原稿、缺少端点、同名旧 PPTX、重新计算哈希后仍与 PDF 像素不一致的 PNG 都须退回。已有审阅文件应保留，重新生成骨架请使用新路径。

新计划模板列出绑定配色的 `color_profile.json` 和 PPTX。无绑定的独立作品或没有演示稿需求时，通过计划明确排除相应输出。打包会从已签收的独立机制报告取得原文清单。单图使用对应 QA 目录，多图按图号分区，多位机制审阅人分别写入 `review-N/`。新旧输出禁止混入同一轮交付。
