"""yt-dlp 封装：取元信息、下载音频。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


def find_ytdlp() -> str:
    """优先用和当前 python 同目录的 yt-dlp（venv 内），再退回 PATH。"""
    sibling = Path(sys.executable).with_name("yt-dlp")
    if sibling.exists():
        return str(sibling)
    exe = shutil.which("yt-dlp")
    return exe or "yt-dlp"


def fetch_meta(url: str) -> dict:
    cmd = [find_ytdlp(), "-J", "--no-warnings", "--no-playlist", url]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError("yt-dlp 取信息失败: " + (result.stderr or "").strip()[:500])
    return json.loads(result.stdout)


def download_wav(
    url: str,
    outdir: Path,
    cookies: Path | None = None,
    quiet: bool = True,
) -> Path:
    """下载最佳音轨并直接转成 16k 单声道 wav，返回文件路径。"""
    outdir.mkdir(parents=True, exist_ok=True)
    cmd = [
        find_ytdlp(),
        "-f",
        "bestaudio",
        "-x",
        "--audio-format",
        "wav",
        "--postprocessor-args",
        "-ar 16000 -ac 1",
        "-o",
        str(outdir / "%(id)s.%(ext)s"),
        "--no-warnings",
        "--no-playlist",
    ]
    if quiet:
        cmd.append("--quiet")
    if cookies:
        cmd += ["--cookies", str(cookies)]
    cmd.append(url)

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError("yt-dlp 下载失败: " + (result.stderr or "").strip()[:600])

    wavs = sorted(outdir.glob("*.wav"), key=lambda p: p.stat().st_mtime)
    if not wavs:
        raise RuntimeError("下载结束但没找到 wav 文件")
    return wavs[-1]
