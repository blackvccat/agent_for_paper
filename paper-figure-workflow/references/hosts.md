# 在不同 Agent 中执行同一流程

Gemini CLI 原生扩展以 skills/paper-figure-workflow/SKILL.md 为轻量入口，向上两层定位插件根，读取 paper-figure-workflow/SKILL.md 和 module.json。直接由 Gemini 阅读、构思、编排与看图，使用同一套本地工具。不要在 Gemini 任务中自动转调 Codex 的 design --auto 或依赖其会话计量。无独立读者须标为未审批。缺生图权限或能力时用可编辑原生矢量。

插件根为 paper-figure-workflow/SKILL.md 所在目录的父目录。原生插件从宿主给出的实际技能路径向上定位，不要猜插件缓存版本。独立技能安装的入口会指向 .runtime 中的同一套文件。不要在插件安装目录内存放论文或运行记录。

1. 保持用户目录为当前目录。先运行 `python3 "/absolute/root/paper.py" doctor --summary`、`python3 "/absolute/root/paper.py" --help`。读取同目录 module.json 的输入、边界和阻塞项。引用文档内其余相对脚本路径均相对模块根。使用同一解释器的守门命令为 `python3 "/absolute/root/paper.py" guard --plan "/absolute/job/.workflow/plan.json" check-plan`。计划锁定实际模块中的 SKILL.md，不能锁外层引导文件。
2. 分清宿主能力。能运行本地命令且能查看图像，才可进行实物设计检查。缺少前者只可协助拟案，缺少后者不作视觉通过判定。无内置生图工具时用原生矢量。正式公式需要 LuaLaTeX。缺数据停受影响部分。查看实际 PDF 和图片，不能从 JSON 推测成图。
3. 只有可用真实 Codex 会话记录且满足冷启动约束时用 production 计量。其他宿主以[完整计划](production.md)和守门程序执行。单图用[Relay](relay.md)时使用实际工作者 ID。没有可信 ID 时禁用该捷径。读者可用独立的新会话。无法安排隔离审查则保留试稿。用量缺失报不可得，区分缓存、开发、实际运行，不能用字数或本机历史替代。
4. 主协调只转交文件路径、角色、哈希及待办。作者按论文正文自主构图。按[版面](composition.md)和[创作](studio.md)比较真实备选。先逻辑框和箭头，后做视觉细化。科学读者与视觉读者必须互不见对方记录，也不可继承作者历史。各自起初只收匿名图、必要角色规则与独立写入路径，封存复述后才可看正文、具体问题与备选稿。以[审阅契约](independent-review.md)、[线路](flow.md)、[视觉证据](art-proof.md)核验。不要用两段自评替代独立读者。
5. 同一终稿经双审通过后，仍须检查原稿授权、实际页预览、交付图源、回填审计及 release。任何拒绝、疑点、错误归属或版本变化均须处理，按受影响环节重做。试装例图不能充当生产签收。

## 安装问题

用 `python3 paper.py verify` 排查是否只复制了技能目录。缺 Python 依赖时在安装说明中选择 setup 或指定现有解释器，普通命令不会下载软件。权限不足时使用获准工作目录并向用户说明。插件没有内置大模型或账号。禁用网络时无需外部生图。涉及第三方模型的材料须遵守用户授权及宿主的数据处理约定。
