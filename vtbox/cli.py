"""命令行入口：一条命令把链接或本地文件变成 Markdown 逐字稿。

用法:
  ./run.sh "<分享文案或链接>"
  ./run.sh -f /path/to/audio.mp3
  ./run.sh "<链接>" -t "自定义标题" --srt          # 附带生成 SRT
  ./run.sh "<链接>" --ts                            # 逐字稿内嵌时间戳
  ./run.sh "<链接>" --json                          # 生成喂大模型的 JSON 中间产物
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from . import __version__
from .audio import ensure_ffmpeg, probe, to_wav16k
from .download import download_wav, fetch_meta
from .extract import canonical, pick_url, resolve
from .paths import runtime_dir
from .render import build_json, build_markdown, build_srt, write
from .segments import Segment, aggregate, merge_short
from .transcribe import clean_text, transcribe

SAFE_NAME_RE = re.compile(r"[^\w\-]+", re.UNICODE)
PART_SUFFIX_RE = re.compile(r"_p\d+$")


def _safe_name(text: str, fallback: str = "untitled") -> str:
    name = SAFE_NAME_RE.sub("_", text).strip("_")
    return (name or fallback)[:60]


def _ensure_16k(src: Path, dst: Path) -> Path:
    if src.resolve() == dst.resolve():
        return src
    info = probe(src)
    if info.get("sample_rate") == "16000" and info.get("channels") == "1":
        print("已是 16k 单声道，跳过转码", flush=True)
        return src
    return to_wav16k(src, dst)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vtbox", description="视频 / 音频 → Markdown 逐字稿"
    )
    parser.add_argument("input", nargs="?", help="视频链接，或含链接的整段分享文案")
    parser.add_argument("-f", "--file", help="本地音频/视频文件（与链接二选一）")
    parser.add_argument("-o", "--out", help="输出 md 路径，默认 output/<id>.md")
    parser.add_argument("-t", "--title", help="标题，默认取视频标题或文件名")
    parser.add_argument("--cookies", help="cookies.txt 路径（抖音等风控站点用）")
    parser.add_argument("--lang", default="zh", help="识别语言，默认 zh，不要用 auto")
    parser.add_argument("--srt", action="store_true", help="同时生成同名 SRT 字幕")
    parser.add_argument(
        "--ts", action="store_true", help="逐字稿内嵌时间戳（每段一行，加 [HH:MM:SS]）"
    )
    parser.add_argument(
        "--json", action="store_true", help="生成喂大模型的 JSON 中间产物（句数组+时间戳）"
    )
    parser.add_argument("--keep-temp", action="store_true", help="保留 temp 下的音频")
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.input and not args.file:
        print("缺少输入：给一个链接或含链接的文案，或用 -f 指定本地文件", file=sys.stderr)
        return 2

    root = runtime_dir()
    temp_dir = root / "temp"
    output_dir = root / "output"

    ensure_ffmpeg()

    meta: dict = {}
    source_url = ""
    video_id = ""
    title = ""
    to_clean: list[Path] = []

    if args.file:
        source = Path(args.file).expanduser().resolve()
        if not source.exists():
            print("文件不存在: " + str(source), file=sys.stderr)
            return 2
        video_id = _safe_name(source.stem, "local")
        title = args.title or source.stem
        print("准备音频: " + source.name, flush=True)
        wav = _ensure_16k(source, temp_dir / (video_id + ".16k.wav"))
        if wav != source:
            to_clean.append(wav)
    else:
        raw = args.input or ""
        url = pick_url(raw) or raw.strip()
        if not url.startswith("http"):
            print("没在输入里找到链接: " + raw[:60], file=sys.stderr)
            return 2

        final_url = resolve(url)
        if final_url != url:
            print("短链展开: " + url + " -> " + final_url, flush=True)

        print("读取视频信息...", flush=True)
        meta = fetch_meta(final_url)
        source_url = canonical(str(meta.get("webpage_url") or final_url))
        raw_id = str(meta.get("id") or "")
        video_id = _safe_name(
            PART_SUFFIX_RE.sub("", raw_id) or str(meta.get("title", "video"))
        )
        title = args.title or meta.get("title") or video_id
        duration = meta.get("duration")
        if duration:
            seconds = int(float(duration))
            meta["duration"] = str(round(float(duration), 1)) + "s"
            print("%s（%d 分 %d 秒）" % (title, seconds // 60, seconds % 60), flush=True)

        downloaded = download_wav(
            final_url,
            temp_dir,
            cookies=Path(args.cookies) if args.cookies else None,
        )
        to_clean.append(downloaded)
        wav = _ensure_16k(downloaded, temp_dir / (video_id + ".16k.wav"))
        if wav != downloaded:
            to_clean.append(wav)

    info = probe(wav)
    rate = info.get("sample_rate")
    channels = info.get("channels")
    if rate or channels:
        print(f"音频规格: {rate} Hz / {channels} 声道", flush=True)
    if rate and rate != "16000":
        print("警告: 采样率不是 16000，识别质量会明显下降", file=sys.stderr)

    need_ts = args.srt or args.ts or args.json
    result = transcribe(wav, language=args.lang, with_timestamps=need_ts)

    if need_ts:
        segments = aggregate(result.get("words", []), result.get("timestamp", []))
        segments = merge_short(segments)
        print("切出 %d 段" % len(segments), flush=True)
        if not segments:
            # 兜底：时间戳聚合失败就退回纯文本
            segments = [Segment(clean_text(result["text"]), 0, 0)]
    else:
        segments = [Segment(clean_text(result["text"]), 0, 0)]

    if source_url:
        meta.setdefault("source", source_url)
    if "bvid" not in meta and video_id.startswith("BV"):
        meta["bvid"] = video_id

    out_path = Path(args.out) if args.out else output_dir / (video_id + ".md")
    write(out_path, build_markdown(title, segments, meta=meta, with_timestamps=args.ts))

    if args.srt:
        srt_path = out_path.with_suffix(".srt")
        write(srt_path, build_srt(segments))
        print("字幕: " + str(srt_path), flush=True)

    if args.json:
        json_path = out_path.with_suffix(".json")
        write(json_path, build_json(title, segments, meta=meta))
        print("中间产物: " + str(json_path), flush=True)

    if not args.keep_temp:
        for path in to_clean:
            if path.parent.resolve() != temp_dir.resolve():
                continue
            try:
                path.unlink()
            except OSError:
                pass

    print("完成: " + str(out_path), flush=True)
    return 0
