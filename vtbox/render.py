"""输出格式：Markdown 逐字稿 / SRT / JSON 中间产物。

时间戳是「先分段、再决定输出形态」的产物，与具体格式无关。
JSON 是喂给下一步大模型的中间产物（句数组 + 每句时间戳），
Markdown 知识卡片是最终给人看的产物。
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from .segments import Segment
from .transcribe import MODEL_NAME


def _yaml_str(value: str) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return '"' + text + '"'


def _fmt_ts(ms: int) -> str:
    """毫秒 -> HH:MM:SS。"""
    total = max(0, ms) // 1000
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def build_markdown(
    title: str,
    segments: list[Segment],
    meta: dict | None = None,
    with_timestamps: bool = False,
) -> str:
    meta = meta or {}
    lines = ["---", "title: " + _yaml_str(title)]
    for key in ("source", "bvid", "duration"):
        if meta.get(key):
            lines.append(f"{key}: {meta[key]}")
    lines.append("transcribed: " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    lines.append("model: " + MODEL_NAME)
    lines.append(f"chars: {sum(len(s.text) for s in segments)}")
    lines.append(f"segments: {len(segments)}")
    lines += ["---", "", "## 逐字稿", ""]

    for seg in segments:
        if with_timestamps:
            lines.append(f"**[{_fmt_ts(seg.start_ms)}]** {seg.text}")
        else:
            lines.append(seg.text)
    return "\n".join(lines) + "\n"


def build_srt(segments: list[Segment]) -> str:
    """标准 SRT：字幕时间码用毫秒，占位符为逗号。"""
    blocks: list[str] = []
    for i, seg in enumerate(segments, start=1):
        start = _srt_time(seg.start_ms)
        end = _srt_time(seg.end_ms)
        blocks.append(f"{i}\n{start} --> {end}\n{seg.text}\n")
    return "\n".join(blocks)


def _srt_time(ms: int) -> str:
    ms = max(0, ms)
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def build_json(
    title: str,
    segments: list[Segment],
    meta: dict | None = None,
) -> str:
    """中间产物：句数组 + 每句起止时间（毫秒与 HH:MM:SS 双格式），供大模型消费。

    这是给机器读的，不做语义分段——分段留给大模型按内容自行决定。
    """
    meta = meta or {}
    payload = {
        "title": title,
        "source": meta.get("source", ""),
        "bvid": meta.get("bvid", ""),
        "duration": meta.get("duration", ""),
        "segments": [
            {
                "text": seg.text,
                "start_ms": seg.start_ms,
                "end_ms": seg.end_ms,
                "start": _fmt_ts(seg.start_ms),
                "end": _fmt_ts(seg.end_ms),
            }
            for seg in segments
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
