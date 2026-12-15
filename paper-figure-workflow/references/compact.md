# 单图分批执行

仅用于已授权、可依据正文推导的单张独立方法图，保留 fast 全部契约。多图、原位回填、图集或外部素材走 production.md 原流程。作者按阶段读 production.md 和引用，读者只取自己的契约。每位代理清空历史，工作记录持久化在本次目录，先读顺序不变。

## 控制实际开销
- 一次读取本阶段必要字段和原文段落。按 ID 取样结构，例如只打印列表首项的键和长度。命令与真实检查批量执行，回传最小诊断及下一步，完整文件留在磁盘。不要回传整页 JSON、图片编码或反复打印帮助。首看终图必须看图，先用最终物理尺寸校样，再按疑点查原分辨率、灰度和局部。
- 由另一个独立协调者接收完成通知。作者发出终审委托后停在 checkpoint，释放当前轮次，禁止循环查状态、定时唤醒或为等审再读旧材料。两份意见到齐，串行核验。长作者上下文可把封装交给空白上下文使用原计划和已签收实物，维持原角色授权，各角色真实记录均计入。不得压缩审查范围或略去失败轮。模型日志有实际计数时使用 usage --log LOG --root-turn-id TURN --author-thread ID --phase-plan PLAN，其他线程另计。无日志注明不可得。

## 作者
1. 新建 RUN，仅放 input/paper.pdf。确认正文可推导、范围和尺寸。执行 python3 harness/cli.py compact start --run RUN --slug ID --pages 2-4 --size 420 210 --scope TEXT --authorization TEXT。页码尺寸按项目指定。一次锁双份原稿、check-plan、begin survey、体检、勘测、字体与颜色、正文索引。勘测结果不支持推导时停止当前图并修订。
2. 在模块根使用 Python 批处理。from harness.compact import Job, read, write, ref, sha, cli, SCI, VIS, COVER。J=Job("RUN")。J.w 为 .workflow，J.s 为 scratch，J.f 为 scratch/ID，J.t 为其 story，J.r 为 scratch/reviews，J.src 为原 PDF，J.d 为 deliverables。write(Path,dict) 新建。ref(Path,base) 绑定相对路径及哈希。cli("命令","--参数",path,...) 执行并返回字典，不直接回显。J.step(key)["outputs"] 相对 J.w。改变计划走 guard amend。
3. J.finish(key,observations,verdict) 绑定本人的自检，observations 必须逐项提供 {检查ID: (判断,证据Path或列表,独立观察)}，判断与 verdict 显式 pass 或 fail。J.begin(next_key) 先核上游。survey 后 begin mechanism，同时另请 COVER 先保存原文义务。作者另存 J.f/source_inventory.json，再写 facts、mechanism 和 J.w/checks/mechanism_review.json。审阅人材料在 J.r/mechanism。自检完成后 J.accept("mechanism",{COVER:J.r/"mechanism/review.json"})。
4. begin blueprint。按 divergence、method-reading、typography 设计。J.t/reading.json、concepts.json、board、decision.json、story.json、evidence.json，独立盲读为 J.r/sketch/critique.json。letter-method 独立目录，compose-method 的 out-dir 为 J.t/proof。蓝图引用 explanation.agent_story。对照实绘签收，finish 后 begin canvas。
5. J.render(raw_path,mode) 将未绑定的正式场景依次匹配字体、颜色、测字并渲染，相对引用以 J.f 为基。draft 在独立目录预演。baseline 只冻结一次，生成库存与 300 DPI 前图。final 重新核验并生成对照。作者亲看，必要时修正。J.scaffold("canvas",J.owner,kind,J.f/(kind+"_review.json")) 只填机械字段，kind 取 semantic 和 visual，须逐项独立填实再 finish。审阅者的文件与作者分开。
6. 同时启动 SCI、VIS，作者让出轮次。两人分别完成后，核对结论和证据。仅两人通过时 J.accept("canvas",{SCI:J.r/"science/review.json",VIS:J.r/"visual/review.json"})。退回按 fail/reopen，保留失败和新证据。begin approved_figures 后 J.package() 按实际依赖打包、异地重绘、验证像素，检查后 finish，J.release() 签发并重验。可用 compact status --run RUN 查看当前指纹。

## 独审
独立只写被分配的 review 目录 D，先保存盲读或原文清单，再读取作者映射。按独立审阅契约写 D/mechanism_review.json 或 D/{semantic,visual}_review.json，终审用 J.scaffold("canvas",角色,kind,路径)，禁止读取作者自审或另一人的结论。运行对应核验。外层 J.report(key,角色,D/"review.json",observations,verdict)，同上逐项显式填写，证据含自己的详细报告。只交回路径、结论和阻碍。草图读者只看匿名板，单独提交 critique.json。

新任务优先按 [分阶段隔离](relay.md) 绑定物理执行者，避免在同一个长作者会话从开始一直执行到签发。
