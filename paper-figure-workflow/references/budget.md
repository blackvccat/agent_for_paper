# 独立生产与成本

## 调度
用户授权新主会话后，从空白根线程执行。禁止从开发对话 fork，禁止粘贴聊天记录。主会话只读此段和统一入口，运行以下命令。目录必须全新。给各个角色只发批次路径、键、角色名、读写边界和相应小节。所有代理使用无继承上下文，按完成通知接力或长等待，不逐个轮询。不要在根会话读图、写设计、修改工具、收集长日志或重做子任务。代码有故障就封存该次账目，交回开发处理。生产真实消耗包括失败和重试。

    python3 harness/cli.py production start --batch RUN --manifest JOB.json
    python3 harness/cli.py production check --batch RUN
    python3 harness/cli.py production patch --batch RUN
    python3 harness/cli.py production account --batch RUN --out report.json

JOB 路径相对该 JSON。新论文用 {"mode":"compact","items":{"a":"source.pdf"}}，再在 RUN/jobs/a 走 relay.md 的原文、独立防漏、构思、终审、打包。只适用于获准独立图。原稿重排先走完整生产规则。仅当研究范围、文稿、图注和位置不变，且已有独立签发的原生重排版时才用 {"mode":"redraw","snapshot":"old/SKILL.md","items":{"a":"approved-run"}}。旧快照须逐字节匹配。先验原稿、整页、历史签收、底稿、布局与图谱，仅复用原科学限制和位置。多篇长任务分批启动，超出上限不要挤入同一主会话。start 会自动并行重验，给长超时。start 之后无须频繁查询。resume 只恢复同一主轮的就绪情况。

redraw 顺序如下。每篇一位 design，先出板就暂停。所有板完成，一位 sketch 独立读匿名板。逐一唤回原作者完成精绘和自检。再并行启动两名全新审稿人 science 与 visual。两人完成后才运行 patch。交给全新 audit 查验并签发。check 应显示每篇 remaining 为空。角色未读完不得代签，读者可否决整个方案。若有实质问题须退回重新设计并保留失败记录，新修订须新双审，未通过的稿件不得交付。灰度、首读、正文和整页核验均保留。

## 共用
只加载当前阶段的规范，专业判断依原生产与独审规则。先从项目根用 Python 做文件式交接。命令输出只取必要部分，脚本和草图存在自己的 J.folder 下，禁止修改模块。可分批并行确定性检查。所有判断文字由该角色撰写，观察需具体且互异，每条至少 8 个字符。仅报就绪或具体阻碍，勿向根发送文章和评语。每阶段争取十余次以内的模型响应，勿反复读取历史。

    from harness.press import Job,group,label,read
    J=Job('RUN','a','design')  # 换成实际批次、键、角色

J.run 为独立运行目录，J.src 为原稿，J.base 为稿件校样，J.native 为当前图，J.prior 为已核准版的 layout。角色绑定时自动检查 CODEX_THREAD_ID、会话来源和实测用量。每次调用可重新构造 Job。只写自己负责的新稿。每篇读取用到的段落，必要时直接查 J.src。勿将图注当原文。没有标明的值不得生成。

## design
先 print(J.brief()) 得到原文摘录、条件、各 claim ID、固定论文尺寸 W H（pt）和不可变图注。用原文复核。原创构图，不看旧图，不按词套选图式。先在 J.folder 编写可重复运行的自由矢量代码，写好三稿可供后续精绘。所有构图都使用 SVG 内部字符串，不带外层 svg，画布 0 0 W H。可写任意静态矢量几何，group(id,*片段) 返回一组，label(短ID,x,y,文字,anchor='start',fill='#202428') 自动给 ID 加 label- 前缀，允许 anchor 取 middle 或 end。预留实际 9–10 pt 科研字体，标签不加变换、不加公式与长解释。不必使用这些辅助函数。每稿至少一个有意义的局部组 ID 为 witness，删除后须失去一层含义且仍有其余可读对象。

    path=J.board(ideas,sketches)

ideas 为 6 至 10 个 (问题,视觉入口,图形关系,误读风险,取舍理由) 元组。sketches 为前 3 或 4 个对应 (claimID,完整SVG内层字符串) 元组，取该稿 witness 表达的那项 claim。看过板后让出，等待独审。恢复后只读 read(J.folder/'critique.json')。选独立读者保留的一稿，选定的 witness 几何形状必须可辨且与草图一致。精绘需要表达全部主张，修正评语中的风险。

    candidate=J.render(choice,parts,ink,trades,reason,correction,intent,size=9.2)
    J.seal(candidate,notes)

choice 是 A/B/C 或 D，parts 为最终完整 SVG 内层字符串，ink 为 {每个claimID:'对应图形ID 空格分隔'}，须可见、去字后有实义且主草图的 claim 包含 witness。trades 按草图次序填每个 (收益,代价)，reason 说明为什么保留该细节，correction 说明改进。intent 是 (具体对象,核心关系,反事实,省略范围,最终选择) 五段不同的判断。size 不低于原最低值。看 candidate/'proof/figure.png' 与 grey.png，再写 notes 字典，键为 evidence caption legibility flow，各自描述证据、图注、可读性与版式。seal 才创建完整候选 PDF 和封存，正式回填须等双审。不能自行改论文版式和其他材料。

## sketch
逐篇仅看 J.board_dir/'board.png'，不读取原文或作者计划。用 J.judge(preference,rows) 独立评比。preference 选 A/B/C/D 或 none，rows 为每稿 (keep或reject,第一眼读到什么,去掉文字能读到什么,具体误读风险)。全部否决就停止该项。

## science 和 visual
两位审稿人平行隔离。分篇先看 J.native/'ink/blind.png' 然后 without-witness.png，分别用 J.blind(第一眼解释,消去后丢失的关系,仍可读的关系) 封存。再看 J.native/'proof/figure.png'、grey.png 和 J.base/'candidate.png' 整页。核对 J.src、J.brief() 的相关段落、J.base/'format.json' 与旧稿 J.prior/'candidate.png'，最后复核对应主张。审稿人不能互看。科学审读核清原文、推断、证据范围；视觉审读核清图形编码、线端、阅读层次、打印尺寸和色觉。图形须能表达方法，文字用于识别。通过时逐项明确填入真实结论。

    J.approve(prefer=preferred,label_dependency=dependency,unresolved=issues).review(verdict,claims,alternative,objection,resolution,field_notes,page_notes)

可签收仅当 preferred 为 candidate、dependency 为 identification_only、issues 为空列表、verdict 为 pass。claims 为 {每个claimID:(看见的证据,具体误读风险)}，中间三段各写备选、质疑、消解依据。field_notes 科学角色填 (证据,推断,限定)，视觉角色填 (编码,主次,印刷)，page_notes 两人各填 (讨论位置,格式适配,位置风险)。否决则报缺陷，不得调用通过接口。

## audit
核查 J.base 下的 page.png、finalcheck.json、audit/preservation.json 和实际正式论文。复核原文、原签发稿、冻结空白底稿与本次双审预览，核对位置、题注、超链接和字节链。用 J.finish(verdict,位置观察,内容连续性,引用核查) 签发独立判断。verdict 仅在确认通过时为 pass。程序重验签发后才可交付。

## 核算与限制
上下文预算在登记、提交和批命令检查点执行，并非服务端实时限流。首请求 4 万输入，主线程峰值 4.7 万、45 次、总量 120 万；单个执行线程峰值 7.2 万、32 次、总量 140 万。接近上限先保存文件。作者接力可用 production rotate --batch RUN --unit KEY --role design --reason REASON，旧线程费用保留，不允许替换已读稿的独立审稿者。批次过大拆新根。不能获得真实计数就明确中止计量，不凭模型自报。account 在生产结束后由外部观察者运行，可附 --dev-thread ID --dev-turn TURN 单独计开发，开发与生产不得共用任何物理线程。未登记角色、用量缺失、线程未闭合或超限要明示。计数含缓存重读，未缓存输入与输出分项列出，不能直接解释为金额。文件协议不提供系统级隔离，不证明人工判断正确。

桌面端新主会话可以沿用发起动作的 root_turn_id。只有 agent_created_thread、app_tool_create_thread、首轮、本地 turn_id、上级追踪关系及空白线程均经核对才允许该情况。使用物理线程子树加追踪编号计量，两个子树须无任何物理线程交集。不得只用追踪号归类。失败启动单独留账。compact 通过 Relay 绑定，原生重绘还核对签发报告的物理工位。
