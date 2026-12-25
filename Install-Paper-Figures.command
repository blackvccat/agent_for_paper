#!/bin/zsh
# Finder convenience for a user-selected, offline, per-user installation on macOS.
set -e
cd -- "$(dirname -- "$0")"
echo '正在为当前 macOS 用户安装论文配图工作流，已有同名目录将保留。'
python3 paper.py install-skill "$HOME/.agents/skills"
echo '已安装。请在 Codex 新会话中使用。若未发现，请重启 Codex。'
