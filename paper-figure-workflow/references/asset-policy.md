# 素材用途与证据边界

先判断读者会从这处图形读出什么事实，再决定用什么画。清楚的原生图可以直接交审。全图不设生图次数或图标数量要求，旧装饰可以删除。生图仅用于可选的局部概念表达。

| 要传递的信息 | 合适的表达 | 证据要求 |
|---|---|---|
| 操作、方向、关系、阶段、公式、标注、比例、图例 | 原生矢量对象 | 逐项对应机制，科学结构保持可编辑 |
| 定性示意，如几种形态、示意分组或方向 | 原生 `mini_plot` 或图形 | 明确示意范围，避免虚假的读数精度 |
| 测量、实验结果、样本或精确计算 | 由原始数据或可核对的计算绘制原生定量图 | 绑定数据来源，独立核对每组值、单位及变换 |
| 实拍、实验影像、界面截图、真实设备或场景的准确再现、授权现成插图 | 直接使用授权原件，或依据可验证规格作精确原生绘图 | 保留真实来源，禁止生成、补绘、风格化或用模型替代缺失部分 |
| 不承载观察事实的局部概念，如抽象的存储或聚合符号 | 主动用内置 `image_gen` 试画合适的外观，与原生图标同尺寸择优 | 限定概念用途，保留完整生成或编辑证据 |

缺少真实数据、原图、授权或准确规格时，记录具体缺口并阻塞受影响的图。不能按趋势描述推造样本、把汇总量扩成曲线、猜测未提供的结构，或给必要实证改贴“示意”标签。

## 原生图与定量图

新蓝图在顶层声明 `explanation`。全原生图在 `art_direction` 中使用 `"asset_slots": []`，场景无需 `asset_slot`。原生图标、结构和文字继续接受全图盘点、科学及视觉审阅。

每个 `mini_plot` 在对象内填写 `plot_provenance`，下面两种写法按实际用途选用。

```json
{"plot_provenance":{"kind":"schematic","reason":"只表示类别之间的形状差异，横纵坐标不代表观测值。"}}
```

```json
{"plot_provenance":{"kind":"quantitative","source_anchor":"table_2","source_sha256":"<机制来源文件的实际 SHA-256>","transform":"按第 2 至 8 行原顺序取时间和测量值，秒换算为分钟，保留全部记录。"}}
```

定量图需有原生数据标记。图元 ID 写进对应机制节点的 `node_bindings[].scene_ids`。其 `source_anchor` 指向该节点使用的机制锚点 ID，锚点的 `source_index` 指向 `mechanism.sources`，`source_sha256` 与该文件实际字节一致。记录系列、样本、单位、范围和处理过程。多份数据合并时保留各原件、合并过程及用于绘图的可核对数据表。需要区分示意和实测时在图内清楚标明，保留原稿图注。

## 外部素材槽位

沿用[蓝图与审阅契约](review_contracts.md)中的槽位 ID、父容器、最小印刷尺寸、用途、机制映射及风格。下列字段在蓝图 `art_direction.asset_slots[]` 与相同 ID 的场景 `asset_slot` 中保持一致。许可必须写 JSON 布尔值。嵌套分组和框内的对象同样检查。

- 原件使用 `asset_kind` 取值 `photograph`、`screenshot`、`experimental_image`、`accurate_depiction` 或 `supplied_artwork`。填写 `semantic_subject`、`allow_generation: false`、`source_anchor` 和 `source_sha256`。来源规则同定量图。画布直接装入原件或同字节副本，支持 PNG、静态 SVG，按 `fit: contain` 保持纵横比。禁止用抠图、重采样、拉伸等方式改写实证。遇到不支持的格式先取得可核验的兼容原件或走另行核验的确定性流程。
- 可选概念图只接受 `concept_icon` 或 `concept_schematic`。填写 `semantic_subject` 和 `allow_generation: true`，通过蓝图的 `mechanism_node_ids` 说明概念，不绑定实证原件。主题、风格或提示词要求真实再现时退回选材。文字、科学箭头、刻度、数据、精确解剖或工程结构由画布承担。
- 每个最终 `image` 都必须有对应槽位。草稿允许使用 `icon` 或 `box` 占位。改变用途、改用原生对象或删除预留素材时，先同步修订蓝图及相关依赖。历史蓝图可只读复核，旧槽位不授权新生图。

## 执行与复核

```sh
python3 harness/cli.py list-slots --scene scene.json --out slots.json
python3 harness/cli.py prepare-asset --asset-kind concept_icon --input raw.png --output icon.png --bbox 12 16 36 40 --report icon.prep.json
```

`list-slots` 的 `slots` 和 `slot_count` 仅含允许生成的概念，`evidence_slots` 仅列原件 ID。第二条命令只用于已决定采用的概念素材，按实际槽位替换用途和坐标。使用内置工具后逐项检查主体、构图、文字、水印、瑕疵、透明边缘、文件完整性、尺寸与印刷效果。保留原始返回文件、处理报告和最终 PNG，有效分辨率至少 300 DPI。禁止用实证图作为编辑参考、抠图输入或生成成品。

审稿时 `generations` 和 `retained_generations` 合计恰好覆盖每个概念图像一次。实证原图、原生图形和数据图不列入其中。新生成项保留 `style_contract`、`provider=builtin_image_gen`、操作、完整提示词、风格 ID、最终素材和处理报告的路径与哈希。编辑另附概念参考图的路径和哈希。复用项追溯原始审阅及同槽同字节证据。全原生或仅用实证时无需生图风格合同和豁免证明，仍须完成整图及逐项对照。

校验程序核对声明、文件身份、对象和来源关联。文件哈希无法证明拍摄真实性、授权范围或数值换算正确，文本提示检查也无法识别所有误导性描述。科学审阅在 `evidence_origin` 记录来源和数值复核，视觉审阅在 `illustration_boundary` 说明成图能否清楚区分示意与实证。

## 可撤除的局部插图

先用原生图讲清逻辑，确认撤掉插图读者仍能找到同一输入、动作、条件、输出和数据依据。只有不要求现实准确且能帮助识别对象的辅助意象才可进入 concept_icon 或 concept_schematic。可用内置 image_gen 单独生成局部插画，沿用原有生成凭据、抠图、尺寸、边缘、文件身份和独立审阅流程。禁止要求模型生成整张方法图、箭头、公式、标签、坐标、数据点、实验帧或与真实输入可能混淆的替代样本。模型输出不能担任连线端点。没有合适位置时用全矢量。

有嵌入 PNG 的正式 scene 在 art-proof 前执行以下检查。只接受已登记且和本地文件逐字节一致的图片。原有来源和生成历史检查仍须通过。

```sh
python3 harness/cli.py logic-proof --scene scene.json --svg figure.svg --out-dir separation
```

full.png 保留所有图层。without-concepts.png 只移除可选概念 PNG，必须保留真实证据。geometry.svg 去掉全部位图，仅供 ink-proof、studio 结构检查和 art-proof 机械重放，不可交付或冒充无插图的论文。正式盲读先看完整成稿。两人各自封存后在 studio.illustrations 给出 proof_sha256、native_path、remaining_evidence、visual_contribution、按图片 ID 的 assets 观察和 decision。对照实物能证明必要信息没有依赖概念插画后才可 accept。生成素材无益、影响可读性或可能误导时移除，改稿后重新双审。全原生稿不增加模型调用。
