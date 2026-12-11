"""ffmpeg 封装：检测、探测、转 16k 单声道 wav。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class FFmpegMissing(RuntimeError):
    pass


def ensure_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise FFmpegMissing("找不到 ffmpeg，先装: sudo apt install -y ffmpeg")
    return exe


def probe(path: Path) -> dict[str, str]:
    exe = shutil.which("ffprobe")
    if not exe:
        return {}
    cmd = [
        exe,
        "-v",
        "error",
        "-show_entries",
        "stream=sample_rate,channels,codec_name",
        "-show_entries",
        "format=duration,size",
        "-of",
        "default=noprint_wrappers=1",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    info: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            info[key] = value
    return info


def to_wav16k(src: Path, dst: Path) -> Path:
    """转成 FunASR 唯一认的规格: 16kHz 单声道 s16le PCM。"""
    exe = ensure_ffmpeg()
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        exe,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
        "-ar",
        "16000",
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("ffmpeg 转换失败: " + result.stderr.strip()[:500])
    return dst
