# Agent for Paper — 论文原位补图工作流 (`v3.5.1-harness`)🐱🐱🐱

面向无源码学术 PDF 的**原位补图**与**出版级科研配图** Agent Harness 模块。支持从原稿勘测图槽、源优先机制还原、声明式纯矢量绘制、局部图标美化、独立盲读与视觉美学审阅，到增量原位回填 PDF、六项无损保留审计以及零 PowerPoint 原生可编辑 `.pptx` 导出的全流程本地离线闭环。

## 核心特性

- **四大顶会出版级母版**：内置 `nature_editorial`、`neurips_ml`、`acl_compact`、`ieee_systems` 纯平哑光母版，自动执行去 AI 味与几何防漏洞审计（零装饰渐变、零透明阴影、受控圆角、极简折线、250% 局部特写与全端点巡检）。
- **源优先机制还原与独立会签**：先依据原文重建无坐标机制图与贡献路径，再进入布局与绘制；成图由独立科学盲读与视觉几何审阅并行把关。
- **高效双关模式（v3.5）**：默认启用 `workflow_profile: "fast"`，确定性阶段走 CLI 门禁自动签收，科学防漏与终审双关强制独立审阅（高合规归档可切 `"strict"`）。
- **原位增量 PDF 回填与六项保留审计**：原稿只读不改写，增量追加贴图并做字节前缀校验及 144 / 300 DPI 槽外像素比对，确保正文、公式、图注、书签、链接与元数据零破坏。
- **纯矢量与原生可编辑 PPTX**：主链路完全离线，输出纯矢量 `SVG` / `PDF` 与 300 DPI `PNG`，可选零桌面软件依赖的原生 OOXML `.pptx` 导出。

## 环境要求

- **Python**：`>= 3.9`
- **必需依赖**：`PyMuPDF`、`Pillow`、`matplotlib`
- **可选依赖**（原生 `.pptx` 导出）：`fontTools`、`python-pptx`
- **工作流门禁脚本**（`workflow_guard.py`）：仅依赖 Python 标准库

```bash
pip install PyMuPDF Pillow matplotlib
# 可选：启用原生可编辑 PPTX 导出
pip install fontTools python-pptx
```

## 快速开始

```bash
# 1. 环境体检与模块文件 SHA-256 完整性校验
python3 harness/cli.py doctor

# 2. 运行内置自测套件
python3 harness/cli.py self-test

# 3. 查看全部 CLI 子命令
python3 harness/cli.py --help

# 4. 勘测目标 PDF 的图注与空白图槽
python3 harness/cli.py survey --source /path/to/paper.pdf --out-dir runs/demo/scratch/survey
```

### 常用 CLI 命令

| 命令 | 说明 |
|---|---|
| `doctor` | 非侵入式运行环境检查与 43 项核心文件 SHA-256 校验 |
| `survey` | 自动识别图注与可用图槽，输出 `survey.json` 与标注预览图 |
| `check-mechanism` / `check-blueprint` | 校验机制还原、依赖路径覆盖与艺术蓝图契约 |
| `measure-text` | MathText / 文本排版尺寸预检 |
| `render-scene` | 将声明式 `scene.json` 渲染为 `SVG` / `PDF` / `PNG`、几何审计与 250% 巡检图（支持 `--fast` 与 `--export-pptx`） |
| `validate-svg` / `prepare-asset` | 纯矢量 SVG 净度校验与局部语义图标透明抠图预处理 |
| `init-review` / `check-figure-review` | 生成哈希绑定的审阅脚手架并校验科学/视觉终审契约 |
| `patch-pdf` / `audit-preservation` | 增量原位回填 PDF 并执行六项保留审计 |
| `package-deliverables` | 按交付分区打包最终成果与可复现编辑源 |

## 目录结构

```text
.
├── AGENTS.md                  # Agent 入口指引
├── module.json                # 模块能力、输入输出与硬阻塞契约
├── runtime-lock.json          # 运行时与依赖版本锁定
├── 入口核验.json              # 模块文件 SHA-256 完整性清单
├── .codex-plugin/             # 插件清单定义
├── harness/                   # 本地确定性 CLI、渲染引擎、几何/保留审计与测试
└── paper-figure-workflow/     # 工作流规则 (SKILL.md)、门禁脚本、参考手册与模板
```

## Agent 接入指引

将本仓库作为工作区或 Skill 目录接入时，请按 [AGENTS.md](AGENTS.md) 入口先读取 [paper-figure-workflow/SKILL.md](paper-figure-workflow/SKILL.md) 与 [module.json](module.json)，并通过 `harness/cli.py` 执行所有本地确定性步骤。
