"""从分享文案里提取链接，展开短链，并清掉跟踪参数。"""

from __future__ import annotations

import re
import urllib.parse
import urllib.request

# 中文标点必须排除，否则 "https://x.com/1，后半句" 会把后半句吞进链接
URL_RE = re.compile(r"https?://[^\s<>\"'，。、；：！？）】》【「」]+")

# 链接后面常紧跟中文标点，要剥掉
TAIL_JUNK = "，。、；：！？）】》,.;:!?)]}>"

SHORT_HOSTS = (
    "b23.tv",
    "bili2233.cn",
    "v.douyin.com",
    "v.kuaishou.com",
    "xhslink.com",
)

BV_RE = re.compile(r"(BV[0-9A-Za-z]+)")


def find_urls(text: str) -> list[str]:
    """返回文案中所有链接（去重、去尾部标点）。"""
    urls: list[str] = []
    for match in URL_RE.finditer(text):
        url = match.group(0).rstrip(TAIL_JUNK)
        if url and url not in urls:
            urls.append(url)
    return urls


def pick_url(text: str) -> str | None:
    urls = find_urls(text)
    return urls[0] if urls else None


def host_of(url: str) -> str:
    match = re.match(r"https?://([^/]+)", url)
    return match.group(1).lower() if match else ""


def is_short(url: str) -> bool:
    host = host_of(url)
    if host.startswith("www."):
        host = host[4:]
    return host in SHORT_HOSTS


def resolve(url: str, timeout: float = 15.0) -> str:
    """跟随短链跳转拿最终地址；非短链或失败则原样返回。"""
    if not is_short(url):
        return url
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.geturl() or url
    except Exception:
        return url


def canonical(url: str) -> str:
    """去掉 tracking 参数。

    短链展开后的地址常带 buvid / share_session_id / timestamp 一大串，
    写进 frontmatter 既难看又不稳定。B站从 path 里取 BV 号重建，
    多 P 视频保留 ?p=n；其他站点直接剥 query 和 fragment。
    """
    parsed = urllib.parse.urlparse(url)

    if "bilibili.com" in parsed.netloc.lower():
        match = BV_RE.search(parsed.path)
        if match:
            page = urllib.parse.parse_qs(parsed.query).get("p", [""])[0]
            base = "https://www.bilibili.com/video/" + match.group(1)
            return base + "?p=" + page if page and page != "1" else base

    if parsed.query or parsed.fragment:
        return urllib.parse.urlunparse(parsed._replace(query="", fragment=""))
    return url
