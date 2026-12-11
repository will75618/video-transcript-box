"""由字级 words/timestamp 聚合成句级分段。

SenseVoice 开 output_timestamp=True 时，返回的 timestamp 是字级的
（每字一条 30-60ms），长度与 words 相等、一一对应。这里按标点把
words 聚合成句子，每句取首字起始时间和末字结束时间。

不依赖 sentence_timestamp 参数：那个要求配 punc_model，而 SenseVoice
自带标点，两者会打架。自己按标点切更可控。
"""

from __future__ import annotations

from dataclasses import dataclass

# 句末标点：命中即断句
SENT_END = "。！？!?；;"


@dataclass
class Segment:
    text: str
    start_ms: int
    end_ms: int


def aggregate(words: list[str], timestamps: list[list[int]]) -> list[Segment]:
    """把字级 words + timestamps 聚合成句级 Segment 列表。"""
    if not words or len(words) != len(timestamps):
        return []

    segments: list[Segment] = []
    buf: list[str] = []
    seg_start: int | None = None
    last_end: int = 0

    def flush():
        nonlocal seg_start, last_end
        if buf:
            text = "".join(buf)
            if seg_start is None:
                seg_start = last_end
            segments.append(Segment(text, seg_start, last_end))
            buf.clear()
            seg_start = None

    for word, ts in zip(words, timestamps):
        start, end = int(ts[0]), int(ts[1])
        if seg_start is None:
            seg_start = start
        buf.append(word)
        last_end = end
        # 命中句末标点则收句；逗号等句中标点不停，保留在同句内
        if word and word[-1] in SENT_END:
            flush()

    flush()
    return segments


def merge_short(segments: list[Segment], min_ms: int = 800) -> list[Segment]:
    """把过短的句子并到下一句，避免一个"啊""对"单独成段。"""
    if not segments:
        return []
    merged: list[Segment] = []
    for seg in segments:
        if merged and (seg.end_ms - seg.start_ms) < min_ms:
            prev = merged[-1]
            prev.text = prev.text + seg.text
            prev.end_ms = seg.end_ms
        else:
            merged.append(Segment(seg.text, seg.start_ms, seg.end_ms))
    return merged
