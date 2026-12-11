"""AI 专名词典：把语音识别的常见错字还原成标准写法。

为什么要有这个词典：
  SenseVoice 是通用语音模型，不是 AI 术语专家。遇到英文专名（尤其
  说话人语速快、发音含糊时），容易识别成音近的中文或乱码，比如：
    DeepSeek   -> deeps / deep sick / deep seek
    Antigravity-> antigra
    Gemini     -> Gmani / Gmani4 / Gemini 4
    Codex      -> codeex
    Claude     -> cloude / cloud
    Sora       -> sra
    Seedance   -> sdance
  这些错字如果直接交给大模型总结，错误会传导进知识卡片。

方案：在转录文本进入下游（md / srt / json）之前，先按本词典做一次
「长词优先」替换。这样时间戳、逐字稿、中间产物、知识卡片全部受益，
且比让大模型"猜"更可控、可维护。

用法：
  在 transcribe.clean_text 里调用 apply_terms()。
  以后遇到新错字，往 TERMS 加一行，或写到项目根目录 terms.txt。

注意 key 一律小写；替换时按小写匹配（IGNORECASE）。
"""

from __future__ import annotations

import re
from pathlib import Path

# key 全小写，值即标准写法。按 key 长度降序匹配，一次扫描、不级联。
TERMS: dict[str, str] = {
    # 大模型 / AI 公司
    "deep sick": "DeepSeek",
    "deep seek": "DeepSeek",
    "deepseek": "DeepSeek",
    "deeps": "DeepSeek",
    "chatgpt": "ChatGPT",
    "chat gpt": "ChatGPT",
    "open ai": "OpenAI",
    "openai": "OpenAI",
    "openi": "OpenAI",
    "openeye": "OpenAI",
    "openroot": "OpenAI",
    "opne": "OpenAI",
    "anthropic": "Anthropic",
    "cloude": "Claude",
    "clode": "Claude",
    "claude": "Claude",
    # 注意：不收录 "cloud"，它可能指"云/云端"，误伤概率高；
    # Claude 的识别错字主要靠 cloude / clode 覆盖
    # 模型 / 产品
    "antigravity": "Antigravity",
    "antigra": "Antigravity",
    "gmani4": "Gemini",
    "gmani": "Gemini",
    "gemini 4": "Gemini",
    "gemini4": "Gemini",
    "gemini": "Gemini",
    "codeex": "Codex",
    "codex": "Codex",
    "colex": "Codex",
    "sora": "Sora",
    "sra": "Sora",
    "seedance": "Seedance",
    "sdance": "Seedance",
    "nano banana": "Nano Banana",
    "nanobanana": "Nano Banana",
    "nnobananaana": "Nano Banana",
    "midjourney": "Midjourney",
    "stable diffusion": "Stable Diffusion",
    "hunyuan": "Hunyuan",
    "qwen": "Qwen",
    "kimi": "Kimi",
    "minimax": "MiniMax",
    "glm": "GLM",
    # 实测识别结果（SenseVoice 对 AI 工具名的真实错字）
    "loura": "LoRA",
    "lora": "LoRA",
    "opena": "OpenAI",
    "comyoui": "ComfyUI",
    "comfyui": "ComfyUI",
    "comfy ui": "ComfyUI",
    "controlnet": "ControlNet",
    "agen": "Agent",
    "niji": "Niji",
    "nlie": "Niji",
    "sd": "Stable Diffusion",  # 注意：sd 也可能指"SD卡"，AI语境多为 Stable Diffusion，需复核
    # 通用 AI 术语（这些是精确匹配整词才替换，避免误伤普通英文）
    "agi": "AGI",
    "llm": "LLM",
    "mcp": "MCP",
    "rag": "RAG",
    "asr": "ASR",
    "tts": "TTS",
}

# 排序：按 key 长度降序，保证长词先匹配（单次扫描，不级联）
_SORTED_KEYS = sorted(TERMS, key=len, reverse=True)
_PATTERN = re.compile(
    "|".join(re.escape(k) for k in _SORTED_KEYS),
    flags=re.IGNORECASE,
)


def apply_terms(text: str) -> str:
    """对文本做一次 AI 专名纠错，返回替换后的文本。"""
    if not text:
        return text
    return _PATTERN.sub(lambda m: TERMS[m.group(0).lower()], text)


def _external_terms_path() -> Path:
    """用户可维护的外部词典文件（可选），与代码内置词典合并。"""
    return Path(__file__).resolve().parent.parent / "terms.txt"


def load_terms() -> dict[str, str]:
    """合并内置 TERMS 与外部 terms.txt（若存在）。

    terms.txt 格式：每行一条 `错字=正确写法`，`#` 开头为注释。
    外部词典优先级高于内置（可覆盖）。
    """
    merged = dict(TERMS)
    path = _external_terms_path()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                merged[k.strip().lower()] = v.strip()
    return merged
