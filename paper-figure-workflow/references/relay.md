# 独立单图的短上下文执行

默认针对正文可推导、证据充分、无外部素材的独立单图。确切数据图必须从正文、附表或获准的原数据逐项核对。原位、严格归档和多图联动沿用 production.md。每篇独立试用建新目录。材料放在本地，只传下一阶段所需的文件索引。

## 冷启动

计量运行从 [production start](budget.md) 创建独立的批次，再对 jobs 下单图使用本页接口。工作者绑定同时进行线程校验。普通历史任务保持原接口，不能标为经过冷启动核验的实测。

## 主协调

只读本段和统一入口。空白主会话，按下列角色各建一个无继承上下文的 worker。默认用相同模型。禁止开发工作、通读论文、收集完整输出或转述另一位审稿人的判断。给当前执行人 RUN、步骤、角色、计划修订、规则及原稿指纹、可读写范围和本页对应标题。首次仅传用户授权和不可变稿件，避免给盲读者内容提示。由 worker 读自己的规则。主会话通过完成通知接力，长等待或让出，不轮询、不在协调会话重做子任务。正常每次回复只要阻碍或就绪状态和文件名。relay next --run RUN 仅供断点恢复。

1. source 执行 compact start。进入 mechanism 后通知协调者启动 COVER，原文清单落盘之后才看机制。作者先完成自检，COVER 可在自检后一次性签收。需要等待时交还控制权。
2. design 接收 COVER 的真实通过报告，画板落盘后将匿名路径发给 SKETCH 并让出。SKETCH 返回后仅唤回同一 design 一次，完成选案、排版和蓝图。由作者决定表达，不给预设图式。
3. 新 canvas 作者只按已签收的机制、蓝图、选案图及必要正文制作正式场景。画布自检后同时派 SCI 和 VIS，终审各自独立，禁止共享评语。
4. 两份报告均通过时派新 package。失败按 guard fail、reopen 或 amend，保留失败证据，拒绝带病打包。四个作者使用同一逻辑 owner，以物理线程 ID 分别登记，四个审阅人均与作者隔离。角色账本为协作约束，不能替代真实会话日志或审查。
5. 关闭生产会话后，在独立观察会话中执行 session-usage --sessions DIR --thread ROOT --turn TURN。分别列出 observer、execution 与 all_logged。只统计显式根线程的目标轮及其子树，除重后比对逐轮累计。缺口、未闭合或中断必须注明。开发、测试、论文执行和事后分析按独立线程分别统计，不用同期时间段推算费用。

## 所有 worker

读统一入口和本段及本角色小节，完整专业约束按原链接分段读。只在模块根运行。用短脚本批处理，工具日志放本阶段目录，回显键、错误 ID、必要原文及校样。禁止 cat 长模板、历史记录和重复工具帮助。首读、精读、全图印刷与细部复核均不能省略。等待命令完成时使用长超时。

```python
from harness.compact import *
from harness.relay import Relay, SKETCH
R=Relay(RUN)
# 每个角色在首个操作自行绑定。source 先 start。只有 design/package 在 bind 后先 advance。
R.bind(role,stage=stage) # 作者 role='author'，读者 role=COVER/SKETCH/SCI/VIS，无需指定 stage
if role=='author' and stage in ('design','package'): R.advance()
J=R.job()
```

后续脚本直接 R=Relay(RUN); J=R.job()。J.w=.workflow，J.s=scratch，J.f=scratch/SLUG，J.t=J.f/story，J.r=scratch/reviews，J.src=原稿，J.d=deliverables。read(Path)、write(Path,dict) 仅新建、ref(Path,base)、sha(Path)、cli('命令','--参数',Path,...) 返回字典。J.step(key)['outputs'] 相对 J.w。角色只写分配目录，禁止更改插件。J.finish(key,obs,verdict) 自检，J.report(key,role,D/'review.json',obs,verdict) 独审外层。obs 为 {检查ID:(判断,证据Path或列表,自己的具体发现)}，判断和 verdict 都要本人明确 pass 或 fail。外层各项包含本人的详细报告。不要自动填结论。

## source 和 COVER

source 按 production Step 1、2A 执行 python3 harness/cli.py compact start --run RUN --slug ID --pages PAGES --size W H --scope TEXT --authorization TEXT（目录仅有 input/paper.pdf）。绑定 source，核对 J.s/survey/ 下 doctor、survey、style、color、reading 各 json。J.finish('survey',...) 后 J.begin('mechanism')。原文防漏者 COVER 只写 D=J.r/'mechanism'，只读原稿后独立落盘清单，待自检后对照。以下参数都是作者或读者本人提供的事实和判断。

- inv=inventory(J,D,role,scope,{id:(kind,locator,description)})，kind 为 node/dependency/path。作者 D=J.f。必须先写再画图。作者另写 J.f/facts.json。
- 仅作者 graph(J,purpose,boundary,anchors,nodes,edges,contributions,paths)。六类输入按 ID 组织。anchors 值为 (locator,statement)，nodes 为 (kind,label,description,anchorIDs)，edges 为 (fromID,toID,action,signal,phase,anchorIDs)，contributions 为 (statement,anchorIDs,pathIDs)，paths 为 (contributionID,phase,nodeIDs,edgeIDs,reason)。这里所有元素均关键。阶段用 schematic、training、inference 或 both。所有 IDs 字段为列表。
- mechanism_report(J,outdir,role,inv,{义务ID:([所对应ID],观察)},verdict,missing=[],unsupported=[],unresolved=[]) 自动校验。按实际填写缺口。作者 outdir=J.w/'checks'，独审 outdir=D。随后 J.finish 或 J.report 对应 mechanism。

## design 和 SKETCH

同一形态可贯穿草图和精绘。正式脚本用 `from harness.iconography import Identity`，按当篇字体构建 `kit=Identity(style)`。先 `kit.role(name,seed)`，再将 `kit.fragment(layer,key,name,*args)` 返回的可编辑矢量组交给 svg。layer 是唯一组 ID，key 可用 motif、field 或 pinpoint，args 见[视觉身份与图标](design-run.md#视觉身份与图标)。轮廓、角色数、线条及画幅由作者决定。可直接用 kit.pigment(name,key) 定义具体信号的墨色。正式插画另走素材授权流程，fragment 不接受图块。

design 绑定后 R.advance() 接收防漏审阅，再取 J。按 divergence、method-reading 和 typography 设计。from harness.concept_batch import board,compose,svg,group,label。一次脚本运行 board(J,claim_ids,ideas)，6–10 条原创想法各有 id、question、entry、visual_relation、risk、focus 列表、shortlist_reason。入围的 3–4 条另含 svg 字符串和 marks 字典（主张 ID 到各自可见组 ID），不要单独创建 J.t。svg(width,height,*parts)、group(id,*parts)、label(name,x,y,text,anchor="start") 可自由组合。只返回 board、template、critique 三个路径给 SKETCH。SKETCH 先绑定，仅查看板和空表，独立填写 first_read、without_labels、risk，reader=SKETCH，写 J.r/sketch/critique.json。

- 回收后 binding=compose(J,decision,evidence,draw,realization)，draw 为返回精绘 SVG 的无参函数，文字为可编辑 label。由程序填指纹。decision 含 primary、reason、correction、tradeoffs 每张含 id/gain/cost、transfers 每项含 from/claim/to/why。evidence 含 question、answer、scope、language、omissions、evidence 列表(id,block,quote,section,role)、claims 列表(id,subject,change,condition,cannot_infer,evidence,ink_ids)。引用 J.t/reading.json 至少两个正文块。realization 为 {主张ID:dict(node_id=节点,scene_ids=正式图元ID列表)}。
- blueprint(J,binding,bindings,dependencies,art,treatments,choices,language,legend,purpose=...,formulae=...)。bindings 为节点到正式图元列表。dependencies 为依赖到绑定字典，含 representation、reason 和 connector_ids 或 internal_operation 用 container_id、label_ids。art 含 visual_thesis、layout_rationale、hierarchy、negative_space、style_id、palette_reason、reading_order。treatments 为各节点到 (mode,reason)，mode 可用 native_schematic、text。choices 为每张小稿 ID 到 (carrier,risk,focus_node_ids,[(role,node_ids,dependency_ids),...])。language 包含 source/target/anchor，legend 含 reason/entries，参见 legend-policy。显式选择必要公式。J.finish('blueprint',...)。将必要对象、尺寸和用色写入短 handoff.json 或本次原创绘图代码，供下游还原。

## canvas、SCI 和 VIS

canvas 绑定后按 production Step 3–4、独立审阅的检查项执行。只看当前机制、蓝图和 story/proof，不复述历史。原始 scene 放 J.f，J.render(raw,'draft') 批量计算风格、配色、测量并预览。先校验，J.render(raw,'baseline') 冻结一次，亲看基准稿，J.render(updated,'final') 输出正式图和原尺寸对照。保留作者已有 J.f/source_inventory.json。作者两种详细报告均在 J.f，完成自检才 J.finish('canvas',...)。

两位独审先绑定角色并按 independent-review.md 只看图保存首读。SCI 只写 D=J.r/'science'，随后读原稿独立 inventory，最后读映射，crosswalk(inv,D,SCI,mapping) 返回 source_inventory 和 source_coverage。VIS 只写 D=J.r/'visual'，首读后核对端点、颜色、灰度、印刷、前后对照和选案，仅取设计决定，避免显示草图评语。任一角色都不能接触另一终审或作者自审的判断。kind 为 semantic 或 visual，J.scaffold('canvas',role,kind,D/(kind+'_review.json')) 返回仅填机械字段的结构，须本人检查并填齐后写回原文件。inspect_bundle(J,role,D) 按角色执行实物复验。最后独审 J.report('canvas',role,D/'review.json',obs,verdict)。

## package

绑定后 R.advance() 先检查两份独审实物再串行登记，取 J。若缺一份或未通过则停止签发。J.package() 自动拷贝研究稿、核对原证据、重绘并比较。核对实际文件和授权范围后 J.finish('approved_figures',obs,verdict)，通过后 J.release() 签发及独立重放校验。仅返回简短状态。

## design 一次读取

设计作者优先使用本段和上面 design 的字段速查，避免多轮检索实现、整套帮助、整篇文章以及完整模板。先依据原稿和方法契约自主设计，不能从文件名或关键词套版。作者本地脚本可用以下调用，提交板之前一次载入合同，盲读完成后再集中封存。遇到具体校验错误再定位该条契约，禁止循环打印实现。

```python
from harness.concept_batch import brief,board,lock_design,svg,group,label
packet=brief(J)  # 经过绑定的主张、节点、依赖和正文块索引，省略项明确列出
texts=brief(J,blocks=chosen_ids,limit=6000)['text']  # 先读完整方法或提供的相关页
paths=board(J,claim_ids,ideas)
# 暂停作者，另请 SKETCH。匿名读者只看板和空表。保留原作者脚本供后续唤回。
proof=lock_design(J,decision,evidence,draw,realization,bindings=bindings,
    dependencies=dependencies,art=art,treatments=treatments,choices=choices,
    language=language,legend=legend,purpose=purpose,formulae=formulae)
```

每个入围稿要有清晰图形、同一组主张。marks 是 {主张ID:可见组ID}，键为 focus 子集。label(name,x,y,text,anchor='middle') 用标签名后缀和基线，SVG 仅短文本，数学用正式场景 math。选择时保留一处可辨认的非文字局部，直接在 draw 中复用所选几何组。decision.primary 和 tradeoffs.id 为原构思 ID。transfers.to 是相应 claim.ink_ids 中的可见组 ID。claim.evidence 为证据 ID 列表，引用连续至少 12 个字符的正文。各候选 choices 的分组完整覆盖所有节点及各条边一次，组内边必须带齐两端。内部操作需有可见容器和直接标签，勿加解释行。通过后检查 proof/figure.png 和 grey.png，亲自填写 blueprint 自检。仅蓝图校验失败时，可沿用相同选择、原始证据和完全相同的绘制输入修改绑定重试。更换绘画或证据必须重新核对上游。

新方法图计划的初次选稿用无参绘图函数延迟产出。画布与成稿两次复核都要包含 [正式方法图的独立审美与对象证据](design-run.md)。独立设计实测由 `design` 一次执行，不要从长会话逐轮模拟。
