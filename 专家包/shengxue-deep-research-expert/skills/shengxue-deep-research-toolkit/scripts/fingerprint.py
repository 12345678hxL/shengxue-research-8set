#!/usr/bin/env python3
"""Topic fingerprint and similarity helpers for the deep-research toolkit.

All identifiers in English (comments/output may be Chinese). Derived values are
always computed here, never filled by hand.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

STOP = set("的 了 是 在 和 与 及 有 这 那 我 你 他 们 什么 怎么 如何 为什么 一个 可以 需要 最 更 被 把 给 对 从 到".split())
BLOCK_CHARS = set("，。！？、；：“”‘’（）《》【】—_,.!?;:()[]{} -")


def normalize(text: str) -> str:
    text = "".join(ch for ch in (text or "") if ch not in BLOCK_CHARS and not ch.isspace())
    return text.lower()


def ngrams(text: str, n: int = 2):
    t = normalize(text)
    t = "".join(ch for ch in t if ch not in STOP)
    if len(t) < n:
        return {t} if t else set()
    return {t[i:i + n] for i in range(len(t) - n + 1)}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def make_fp(title: str, points, hook: str) -> dict:
    pts = points if isinstance(points, list) else [p for p in str(points or "").split(",") if p.strip()]
    pts = [p.strip() for p in pts if str(p).strip()]
    core = "|".join([normalize(title), "|".join(sorted(normalize(p) for p in pts)), normalize(hook)])
    digest = hashlib.sha256(core.encode("utf-8")).hexdigest()[:16]
    return {
        "fp": digest,
        "title_grams": ngrams(title),
        "point_grams": ngrams(" ".join(pts)),
        "hook_grams": ngrams(hook),
        "points_count": len(pts),
        "title": title,
        "points": pts,
        "hook": hook,
    }


def similarity(a: dict, b: dict) -> dict:
    title_sim = jaccard(a["title_grams"], b["title_grams"])
    point_sim = jaccard(a["point_grams"], b["point_grams"])
    hook_sim = jaccard(a["hook_grams"], b["hook_grams"])
    # Three-factor fingerprint: title semantics + core points + hook type.
    combined = round(title_sim * 0.4 + point_sim * 0.4 + hook_sim * 0.2, 4)
    dup = combined > 0.70 or point_sim >= 0.70
    return {
        "title_similarity": round(title_sim, 4),
        "point_coverage": round(point_sim, 4),
        "hook_similarity": round(hook_sim, 4),
        "combined": combined,
        "duplicate": dup,
        "verdict": "重复/撞车" if dup else "非重复",
    }


def load_pool(path: str):
    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[WARN] pool unreadable: {exc}", file=sys.stderr)
        return []
    return data if isinstance(data, list) else data.get("items", [])


def cmd_check(args):
    cur = make_fp(args.title, args.points, args.hook)
    results = []
    for item in load_pool(args.pool):
        if not isinstance(item, dict):
            continue
        other = make_fp(item.get("title", ""), item.get("points", []), item.get("hook", ""))
        sim = similarity(cur, other)
        results.append({"id": item.get("id", "?"), **sim})
    results.sort(key=lambda r: r["combined"], reverse=True)
    top = results[: args.top]
    verdict = "重复/撞车" if any(r["duplicate"] for r in top) else "非重复"
    print(json.dumps({"fp": cur["fp"], "top_matches": top, "verdict": verdict}, ensure_ascii=False, indent=2))


def cmd_pair(args):
    a = make_fp(args.text_a, [], "")
    b = make_fp(args.text_b, [], "")
    print(json.dumps(similarity(a, b), ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Topic fingerprint and similarity (derived values computed, never hand-filled).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="Check a candidate against a JSON pool")
    c.add_argument("--title", required=True)
    c.add_argument("--points", default="", help="Comma-separated core points")
    c.add_argument("--hook", default="")
    c.add_argument("--pool", required=True, help="Path to JSON pool file")
    c.add_argument("--top", type=int, default=5)
    c.set_defaults(func=cmd_check)

    p = sub.add_parser("pair", help="Compare two texts")
    p.add_argument("text_a")
    p.add_argument("text_b")
    p.set_defaults(func=cmd_pair)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
