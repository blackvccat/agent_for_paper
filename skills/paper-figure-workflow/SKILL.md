---
name: paper-figure-workflow
description: Design scientific figures from paper evidence, draw method diagrams, compare charts, and audit PDF figure placement. 论文方法图、科研配图、数据可视化与原位补图。
---

# Agent for Paper on Gemini CLI

The extension root is two directories above this file. Resolve it from the activated skill location, even if the install path contains spaces. Keep the user's paper directory as the working directory.

1. Read the [shared workflow](../../paper-figure-workflow/SKILL.md) in full. Resolve its relative links from that file. Read [host guidance](../../paper-figure-workflow/references/hosts.md) and [module metadata](../../module.json).
2. Run `python3 "<extension-root>/paper.py" doctor --summary`. Use the actual absolute root. A fresh install needs the Python setup in the [installation guide](../../README.md). Keep generated files outside the extension.
3. Use Gemini itself to read the method, design the figure and inspect rendered images. Follow the shared evidence and independent review rules. Use the local commands through paper.py. For a mechanism study include the plan and the scene in compose-flow. Local drafts never authorize manuscript changes.
4. Do not launch Codex for Gemini tasks. The standalone design --auto experiment is specific to Codex. Without two genuinely separate readers, deliver an unapproved draft and state the missing review. Never imitate other readers, fabricate token counts or use generated pixels as scientific evidence.
