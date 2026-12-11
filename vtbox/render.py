"""输出 Markdown（带 frontmatter，便于以后归档检索）。"""

from __future__ import annotations

import datetime
from pathlib import Path

from .transcribe import MODEL_NAME


def _yaml_str(value: str) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return '"' + text + '"'


def build_markdown(title: str, body: str, meta: dict | None = None) -> str:
    meta = meta or {}
    lines = ["---", "title: " + _yaml_str(title)]
    for key in ("source", "bvid", "duration"):
        if meta.get(key):
            lines.append(f"{key}: {meta[key]}")
    lines.append("transcribed: " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    lines.append("model: " + MODEL_NAME)
    lines.append(f"chars: {len(body)}")
    lines += ["---", "", "## 逐字稿", ""]
    return "\n".join(lines) + body + "\n"


def write_markdown(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
