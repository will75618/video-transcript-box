"""命令行入口：把逐字稿 JSON 交给大模型，产出知识卡片 markdown。

用法：
  ZHIPU_API_KEY=xxx .venv/bin/python summarize.py output/BV1P1k1ztEac.json
  ZHIPU_API_KEY=xxx .venv/bin/python summarize.py output/BV1P1k1ztEac.json --provider hunyuan
  ZHIPU_API_KEY=xxx .venv/bin/python summarize.py output/BV1P1k1ztEac.json --provider deepseek

产物默认写到 output/<bvid>.card.md，可用 -o 改。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vtbox.llm import summarize, PROVIDERS


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="summarize", description="逐字稿 JSON -> 知识卡片")
    p.add_argument("json", help="逐字稿 JSON 文件路径（vtbox --json 的产物）")
    p.add_argument(
        "--provider",
        default="zhipu",
        choices=list(PROVIDERS),
        help="用哪家模型，默认 zhipu",
    )
    p.add_argument("--model", help="覆盖默认模型名")
    p.add_argument("-o", "--out", help="输出卡片路径，默认 output/<bvid>.card.md")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    json_path = Path(args.json)
    if not json_path.exists():
        print(f"文件不存在: {json_path}", file=sys.stderr)
        return 2

    print(f"[1/2] 用 {PROVIDERS[args.provider]['name']} 总结: {json_path.name}", flush=True)
    try:
        card = summarize(str(json_path), provider=args.provider, model=args.model)
    except RuntimeError as e:
        print(f"失败: {e}", file=sys.stderr)
        return 1

    out = Path(args.out) if args.out else json_path.with_suffix(".card.md")
    out.write_text(card + "\n", encoding="utf-8")
    print(f"[2/2] 完成: {out}（{len(card)} 字）", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
