#!/usr/bin/env bash
# 固定入口：把链接或本地文件转成 Markdown 逐字稿
#   ./run.sh "<分享文案或链接>"
#   ./run.sh -f ~/录音/访谈.mp3
#   ./run.sh "<链接>" -t "自定义标题" --keep-temp
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python -m vtbox "$@"
