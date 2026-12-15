# 从原文到读者

适用于新计划。历史签收只按原工作流快照核验。先读原方法、研究问题、比较条件、限定和首次讨论，给每项可见主张编号。图注薄弱时回查方法、实验和附录。先问读者应当能指出哪一处变化、排除哪一种解释。让不同假设竞争，用原文淘汰不成立的画法。画法、版式、主色和构图均由该次证据决定。允许必要的框、符号和公式，不给任何形状配额。真实图像与数据只取可核查材料。禁止生成伪造实验记录。

## 版式在先

量纸张、标题块、首栏摘要、正文栏边、栏距、行距、题号、图注字号和图表浮动惯例。以会务说明和作者稿为依据，禁止凭领域猜规则。标出首次实质讨论和显式引用，二者不一定重合。TBD 是任务线索。先比较单栏、跨栏或邻页的整页效果。核查标题摘要、前后段落、断词、孤行、公式、表、页码、行号和超链接。不得压缩正文硬塞。仅允许原位补图时，超出授权槽须停下。授权重排后，走 manuscript_revision，保留原 PDF 并使用新目标。常规 figures_only 不得擅动正文。

## 视觉证据

草图阅读逐张写 verdict，值为 keep 或 reject。读者可以写 preference 为 none，作者须重新发散。先禁止一切文字，判断具体对象间的变化能否读出。标识、单位、图例可依赖文字。若依赖一串标题、整句解释或框名才能知道发生什么，退回构思。不要用框的数量、坐标差异或色差自动判优。引用实物，说明一个被放弃的方案好在哪里、为何仍选这一版。第一轮按一批构思、一次比较板运行，只为具体缺陷局部重绘。

用 python3 harness/cli.py ink-proof --svg FIGURE.svg --focus MARK --before OLD.svg --out-dir FRESH 生成遮字、灰阶、消去关键标记以及旧图遮字稿。首次制作可省略 --before。MARK 指承载结论的图形组，不能是整幅画、标题或装饰。两名独立读者分别先看 blind.png 再看 without-MARK.png，单独保存初读、失去与保留的关系和两图 SHA-256，再开放正文及作者说明。遮字不能消除所有转曲字形，检查作者提供的标识和图层，发现残字退回。独立审查不能被像素差、代码或作者替代。

双审报告里 communication 按图号索引。compact 读者在各自报告目录写 communication.json 单条记录，工具自动装入。每条填写 reader、role（science 或 visual）、focus、first_read、lost_relation、surviving_relation、blind_sha256、witness_sha256、alternative、objection、resolution。claims 为各项主张独立的 visible 和 risk，常规画布用贡献编号，原生新稿用 story 主张编号。科学审读另填 evidence、inference、qualification，视觉审读填 encoding、hierarchy、print。检查尺度、信号归属、反例和数据生成边界。只有文字用于识别且图形解释充分，才可填 label_dependency 为 identification_only、prefer 为 candidate、verdict 为 pass、unresolved 为空列表。无法解释的结论必须退回。两人不得互看结论后代签。

## 重绘与整页验收

复用原科学图谱时保留原审阅身份，原签收只作来源证明。在原画布后增加必经步骤，publications 每项填写 id、source、study、prior、graph、author、readers（science 与 visual 的独立终审者）、redesign、layout、preview 和 final。使用计划相对路径，终稿须为后继步骤的正式输出。study 包含 reading.json、带审图记录的 story.json、intent.json、compose-method 的 proof 和 ink-proof 的 ink 全部实物，连同版式记录和完整预览声明为输出。intent 标明 object、relation、counterfactual、omission、choice、focus 及 graph 中所有节点和依赖到真实可见主张的映射。若更改科学范围，重建原图谱。两个角色必须另写 discussion、format、placement_risk 和 preview_sha256。两人同时读同一完整候选 PDF。先自检，双审通过后才写正式输出，逐字节比对并复审。

layout 给出 format_evidence、purpose、reading_order、alternative、decision、page、roi、caption_rect、permitted_widths、sample_pages、protected（page 和 rect）、reference_page、reference。所有页码从 1 起，矩形用左上原点 pt。以正文原句判读，排除图注自引。正文确需相邻页时另记 discussion_page 与 separation_reason。以原文行端实测栏边，核验标题等受保护区域，重新比照图面。对非标准布局，缺乏可靠测量时暂停发布并说明。需另做双分辨率审计、字形顺序与链接核查。会签和回放只能证明提供过相应证据，无法证明主观判断正确或审稿者实际身份。

重排每个底稿单独建计划。预览同目录的 blank.pdf 也须声明为输出，保留原稿字节前缀。以它为底稿做六项增量审计，另核对原稿与整份成稿。交付目录只接受获批的目标论文和新稿 proof 中的正式图件，旧图仅留作对照。

启用 `composition_contract` 的计划还须执行[版面、视觉和数据表达](composition.md)。两位读者各自在原 studio 记录内按实物填写 facets。数据稿必须能复算并可与同源备选稿比读，原有盲读顺序不变。
