#!/usr/bin/env bash
# 固定入口：把链接或本地文件转成 Markdown 逐字稿
#   ./run.sh "<分享文案或链接>"
#   ./run.sh -f ~/录音/访谈.mp3
#   ./run.sh "<链接>" --srt           # 同时生成同名 SRT 字幕
#   ./run.sh "<链接>" --ts            # 逐字稿内嵌 [HH:MM:SS] 时间戳
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python -m vtbox "$@"
