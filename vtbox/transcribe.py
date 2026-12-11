"""FunASR 语音识别。

参数是按「中文识别五条」固定下来的，改动前先看清为什么：

  1. 音频必须 16kHz 单声道      -> audio.py 强制转，这条不满足效果直接崩
  2. language 显式设 "zh"       -> 不用 auto，auto 猜错语种就全乱
  3. use_itn=True               -> 不开没有标点、数字不规范，读起来像"不准"
  4. max_single_segment_time=60000 毫秒（官方默认值）
     -> VAD 靠静音切段，这个值只是「连续语音超过该时长仍无静音时强制切一刀」的上限，
        不是每段固定多长。口播句间都有停顿，早在停顿处就切了，轮不到这个上限触发。
        之前误设为 30 秒无依据，已改回官方默认。
  5. 背景音乐 / 多人抢话 / 强口音是物理限制，模型救不回来

实测（同一段 10.5 分钟音频）：
  整段喂   -> 797 字 / 252 秒 / 无标点 / 串句
  加 VAD   -> 3127 字 / 31.6 秒 / 有标点
"""

from __future__ import annotations

import re
import time
from pathlib import Path

MODEL_NAME = "SenseVoiceSmall + fsmn-vad (FunASR, CPU)"

LANGUAGE = "zh"
USE_ITN = True
MAX_SEGMENT_MS = 60000
BATCH_SIZE_S = 60

# SenseVoice 会输出情感/事件标签，rich_transcription_postprocess 把它们变成 emoji
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
LEAD_JUNK_RE = re.compile(r"^[。，、,.;；:：!！?？\s]+")

_MODEL = None


def clean_text(text: str) -> str:
    """去掉 emoji 标签和开头孤立标点，再做 AI 专名纠错。"""
    from .terms import apply_terms
    text = EMOJI_RE.sub("", text)
    text = LEAD_JUNK_RE.sub("", text, count=1)
    text = apply_terms(text)
    return text.strip()


def get_model(verbose: bool = True):
    """惰性加载，一个进程内只加载一次。"""
    global _MODEL
    if _MODEL is None:
        from funasr import AutoModel

        if verbose:
            print("加载模型（首次需下载约 240MB）...", flush=True)
        started = time.time()
        _MODEL = AutoModel(
            model="iic/SenseVoiceSmall",
            vad_model="fsmn-vad",
            vad_kwargs={"max_single_segment_time": MAX_SEGMENT_MS},
            device="cpu",
            disable_update=True,
        )
        if verbose:
            print(f"模型就绪 {time.time() - started:.1f}s", flush=True)
    return _MODEL


def transcribe(
    wav: Path,
    language: str = LANGUAGE,
    verbose: bool = True,
    with_timestamps: bool = False,
):
    """返回 dict（含 text），with_timestamps 时额外含 words/timestamp 字级字段。"""
    from funasr.utils.postprocess_utils import rich_transcription_postprocess

    model = get_model(verbose=verbose)
    if verbose:
        print("转录中...", flush=True)
    started = time.time()
    kwargs: dict = {
        "input": str(wav),
        "language": language,
        "use_itn": USE_ITN,
        "batch_size_s": BATCH_SIZE_S,
    }
    if with_timestamps:
        kwargs["output_timestamp"] = True
    result = model.generate(**kwargs)[0]
    text = rich_transcription_postprocess(result["text"])
    out: dict = {"text": text}
    if with_timestamps:
        out["words"] = result.get("words", [])
        out["timestamp"] = result.get("timestamp", [])
    if verbose:
        print(f"转录完成 {time.time() - started:.1f}s，{len(text)} 字", flush=True)
    return out
