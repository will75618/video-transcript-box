"""大模型调用：读 JSON 逐字稿 -> 出知识卡片。

三家国内 API 都是 OpenAI 兼容的 chat/completions 接口，
只差 base_url、model 名、请求头，所以一个函数通用。

只用标准库 urllib，不引入 openai 第三方包。
"""
from __future__ import annotations

import json
import os
import urllib.request
import urllib.error

# 三家服务商的默认配置。key 走环境变量，不写死在代码里。
PROVIDERS = {
    "zhipu": {
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "env_key": "ZHIPU_API_KEY",
    },
    "hunyuan": {
        "name": "腾讯混元",
        "base_url": "https://api.hunyuan.cloud.tencent.com/v1",
        "model": "hunyuan-lite",
        "env_key": "HUNYUAN_API_KEY",
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "env_key": "DEEPSEEK_API_KEY",
    },
}

SUMMARIZE_PROMPT = """你是视频逐字稿的整理助手。下面是视频的逐字稿，每句前有 [时间戳]（如 [00:00:05]），专名已校正过，个别可能仍有错别字。

请整理成一份「知识卡片」，用 Markdown 输出。以下格式是硬性要求，必须逐条遵守，缺一不可：

# 视频标题
> 一句话概括这个视频讲了什么

## （这里必须写一个你根据本段内容自己拟的简短小标题，禁止用"段落小标题""正文"这类占位词）
> [本段开始的 HH:MM:SS 时间戳] 一句话总结本段要讲什么

- 本段具体内容，写全写细，保留关键细节、数据和例子

## （下一个自拟小标题）
> [本段开始的 HH:MM:SS 时间戳] 一句话总结本段要讲什么

- 本段具体内容……

（视频有几个内容板块就写几个 ## 段，每段都按上面格式：自拟小标题 + 带时间戳的总结句 + 具体内容）

硬性要求：
1. 忠实原意，不编造视频里没有的内容
2. 内容详实，不要精简，按内容板块分段
3. 每个 ## 小标题必须是你自己根据内容拟的、有实际含义的短标题，严禁使用"段落小标题"之类的占位词
4. 每个小标题正下方，必须有一行「> 引用块」，开头必须带时间戳，再写一句本段总结。时间戳必须严格保持逐字稿里 [HH:MM:SS] 的六位格式（如 [00:02:07]），严禁写成 [13:04]、[15:05] 这种缺秒或缺前导零的写法；也不要把"嗯""啊"这类语气词带进总结句
5. 专名保持正确写法（DeepSeek、Antigravity、Gemini、Codex、Claude、OpenAI、Sora、Seedance 等）；仍听不准的英文宁可标注为"某英文工具名"，不要保留乱码
6. 直接输出纯 Markdown 正文，不要用 ``` 代码块包裹，不要加"以下是整理结果"这类说明

视频标题：__TITLE__
时长：__DURATION__

逐字稿：
__TEXT__"""


def _get_key(provider: str) -> str:
    env_key = PROVIDERS[provider]["env_key"]
    key = os.environ.get(env_key, "").strip()
    if not key:
        raise RuntimeError(
            f"缺少 {PROVIDERS[provider]['name']} 的 API Key，请先设置环境变量 {env_key}"
        )
    return key


def _build_messages(json_path: str, prompt_template: str) -> list[dict]:
    data = json.loads(open(json_path, encoding="utf-8").read())
    title = data.get("title", "")
    duration = data.get("duration", "")
    segs = data.get("segments", [])
    lines = []
    for s in segs:
        t = s.get("start", "")
        txt = s.get("text", "").strip()
        if txt:
            lines.append(f"[{t}] {txt}" if t else txt)
    text = "\n".join(lines)
    # 用显式替换，不用 .format()，避免模板里中文花括号被误解析
    prompt = (
        prompt_template
        .replace("__TITLE__", title)
        .replace("__DURATION__", duration)
        .replace("__TEXT__", text)
    )
    return [{"role": "user", "content": prompt}]


def summarize(
    json_path: str,
    provider: str = "zhipu",
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 4000,
) -> str:
    """把 json 逐字稿交给模型，返回知识卡片 markdown 文本。"""
    cfg = PROVIDERS[provider]
    key = _get_key(provider)
    messages = _build_messages(json_path, SUMMARIZE_PROMPT)

    payload = {
        "model": model or cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API 调用失败 HTTP {e.code}: {body[:500]}")
    return result["choices"][0]["message"]["content"].strip()
