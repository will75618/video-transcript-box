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
        "model": "glm-4-flashx",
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

SUMMARIZE_PROMPT = """下面是一段视频的逐字稿，每句话前面都带了一个时间，比如 [02:07] 就是视频 2 分 07 秒的位置。这是语音识别出来的，所以可能有些错别字。

帮我把它整理成一份干净好读的笔记，直接照着做就行：

- 开头写上视频标题，下面用一句话说说这个视频讲的是啥。
- 正文按意思分成几段，一段一段写。每段开头，先写一个 [时间]，表示这段内容在视频的哪个位置，方便回头跳过去看；然后写一句能代表这段意思的话，接着把这段话的内容原样顺下来。
- 不用起小标题，也不用列条目，就像平常说话一样写下来就行。

整理的时候注意：
- 别把内容删短了，也别自己重写，就是把它捋顺。把"嗯""啊""那个"这种口水话去掉，把重复的、断开的句子并顺，明显的错别字改过来。
- 里面提到的英文名，尽量写成正确的写法，比如 DeepSeek、Claude、OpenAI、Gemini、Sora、ComfyUI 这些。实在听不准的英文，就写"某个英文工具"，别留着乱码。
- 直接输出 Markdown 正文就行，不用加"下面是整理结果"这种话，也不用代码块框起来。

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



def _to_mmss(ts: str) -> str:
    """把 HH:MM:SS 转成 MM:SS（不足 1 小时就丢小时位），用于喂给模型的时间戳。"""
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = parts
        if h == "00":
            return f"{m}:{s}"
        return f"{h}:{m}:{s}"
    return ts

def _build_messages(json_path: str, prompt_template: str) -> list[dict]:
    data = json.loads(open(json_path, encoding="utf-8").read())
    title = data.get("title", "")
    duration = data.get("duration", "")
    segs = data.get("segments", [])
    lines = []
    for s in segs:
        t = _to_mmss(s.get("start", ""))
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
    max_tokens: int = 2000,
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
