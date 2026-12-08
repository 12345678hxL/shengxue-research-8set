#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""借鉴率计算与限取校验脚本（脚本算，禁手填）。

规则来源：four-layer-loop.md 第 1/2/5 节（2026-11-30 用户定，不可篡改比例）。
  借鉴率 = 复用的来源观点条数（去重后） / 最终内核观点总条数 × 100%
  判定：借鉴率 <= 40% 且 各来源限取条数达标 -> 通过
  限取：提取 3-5 条 -> 最多复用 2 条；提取 6-10 条 -> 最多复用 4 条。
  评论观点为原创增量，不计入分子。

标识符一律英文，中文仅用于注释与输出文案。
"""

import argparse
import json
import sys


BORROWING_LIMIT = 40.0
EXTRACT_BANDS = ((3, 5, 2), (6, 10, 4))


def reuse_cap(extracted):
    """按原始提取条数返回最多可复用条数；越界返回 None。"""
    for low, high, cap in EXTRACT_BANDS:
        if low <= extracted <= high:
            return cap
    return None


def dedup_ids(raw):
    """逗号分隔 ID 去重，保序；空串返回空列表。"""
    result = []
    if not raw:
        return result
    for part in raw.split(","):
        token = part.strip()
        if token and token not in result:
            result.append(token)
    return result


def source_reuse_count(ids, count):
    """优先用去重后 ID 数；未给 ID 时用条数（无法去重，标记提醒）。"""
    if ids:
        return len(dedup_ids(ids)), True
    return count, False


def check(args):
    """执行借鉴率计算与限取校验，返回 (是否通过, 结果字典)。"""
    errors = []
    warnings = []

    orig_cap = reuse_cap(args.orig_extracted)
    dark_cap = reuse_cap(args.darkhorse_extracted)

    if orig_cap is None:
        errors.append("原视频提取条数 %d 不在 3-5 或 6-10 区间，无法套限取规则" % args.orig_extracted)
    if dark_cap is None:
        errors.append("黑马提取条数 %d 不在 3-5 或 6-10 区间，无法套限取规则" % args.darkhorse_extracted)

    orig_reused, orig_dedup = source_reuse_count(args.orig_reused_ids, args.orig_reused_count)
    dark_reused, dark_dedup = source_reuse_count(args.darkhorse_reused_ids, args.darkhorse_reused_count)

    if not orig_dedup:
        warnings.append("原视频未提供复用观点 ID，无法跨源去重，按条数计分子（有重复计数风险）")
    if not dark_dedup:
        warnings.append("黑马未提供复用观点 ID，无法跨源去重，按条数计分子（有重复计数风险）")

    # 跨源去重：两份 ID 均提供时按并集计分子，避免同源观点重复计数。
    if args.orig_reused_ids and args.darkhorse_reused_ids:
        union = dedup_ids(args.orig_reused_ids + "," + args.darkhorse_reused_ids)
        numerator = len(union)
    else:
        numerator = orig_reused + dark_reused

    # 限取校验：以各源去重后复用条数为准。
    orig_ok = orig_cap is not None and orig_reused <= orig_cap
    dark_ok = dark_cap is not None and dark_reused <= dark_cap
    if orig_cap is not None and not orig_ok:
        errors.append("原视频复用 %d 条 > 上限 %d 条（提取 %d 条）" % (orig_reused, orig_cap, args.orig_extracted))
    if dark_cap is not None and not dark_ok:
        errors.append("黑马复用 %d 条 > 上限 %d 条（提取 %d 条）" % (dark_reused, dark_cap, args.darkhorse_extracted))

    if args.final_total <= 0:
        errors.append("最终内核观点总条数必须 > 0")
        rate = None
    else:
        if numerator > args.final_total:
            errors.append("复用条数 %d > 内核总条数 %d，借鉴率将超过 100%%" % (numerator, args.final_total))
        rate = round(numerator / args.final_total * 100, 2)

    rate_ok = rate is not None and rate <= BORROWING_LIMIT
    if rate is not None and not rate_ok:
        errors.append("借鉴率 %.2f%% > %.0f%% 红线" % (rate, BORROWING_LIMIT))

    comment_count = len(dedup_ids(args.comment_ids)) if args.comment_ids else args.comment_count

    passed = not errors
    result = {
        "passed": passed,
        "orig_extracted": args.orig_extracted,
        "orig_cap": orig_cap,
        "orig_reused": orig_reused,
        "orig_limit_ok": orig_ok,
        "darkhorse_extracted": args.darkhorse_extracted,
        "dark_cap": dark_cap,
        "darkhorse_reused": dark_reused,
        "darkhorse_limit_ok": dark_ok,
        "comment_increment": comment_count,
        "comment_counted_in_numerator": False,
        "borrowed_points": numerator,
        "final_total": args.final_total,
        "borrowing_rate_percent": rate,
        "rate_limit_percent": BORROWING_LIMIT,
        "rate_ok": rate_ok,
        "errors": errors,
        "warnings": warnings,
    }
    return passed, result


def render_text(result):
    """渲染人类可读的校验报告。"""
    lines = ["=== 借鉴率校验（脚本算，禁手填） ==="]
    lines.append("原视频：提取 %s / 限取上限 %s / 复用(去重后) %s 条 -> %s" % (
        result["orig_extracted"],
        result["orig_cap"] if result["orig_cap"] is not None else "N/A",
        result["orig_reused"],
        "达标" if result["orig_limit_ok"] else "超限",
    ))
    lines.append("黑马：提取 %s / 限取上限 %s / 复用(去重后) %s 条 -> %s" % (
        result["darkhorse_extracted"],
        result["dark_cap"] if result["dark_cap"] is not None else "N/A",
        result["darkhorse_reused"],
        "达标" if result["darkhorse_limit_ok"] else "超限",
    ))
    lines.append("评论增量：%s 条（原创增量，不计入分子）" % result["comment_increment"])
    rate_text = "N/A" if result["borrowing_rate_percent"] is None else "%.2f%%" % result["borrowing_rate_percent"]
    lines.append("借鉴率 = %s / %s × 100%% = %s（红线 %.0f%%）-> %s" % (
        result["borrowed_points"],
        result["final_total"],
        rate_text,
        result["rate_limit_percent"],
        "达标" if result["rate_ok"] else "超限",
    ))
    for w in result["warnings"]:
        lines.append("[提醒] " + w)
    for e in result["errors"]:
        lines.append("[不通过] " + e)
    lines.append("总判定：%s" % ("✅ 通过" if result["passed"] else "❌ 不通过，须重写并重新校验"))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="借鉴率计算与限取校验（脚本算，禁手填）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="计算借鉴率并校验限取条数与 40%% 红线")
    c.add_argument("--orig-extracted", type=int, required=True, help="原视频提取的观点条数")
    c.add_argument("--orig-reused-ids", default="", help="原视频复用观点 ID（逗号分隔，用于去重）")
    c.add_argument("--orig-reused-count", type=int, default=0, help="原视频复用条数（未提供 ID 时使用）")
    c.add_argument("--darkhorse-extracted", type=int, required=True, help="黑马视频提取的观点条数")
    c.add_argument("--darkhorse-reused-ids", default="", help="黑马复用观点 ID（逗号分隔，用于去重）")
    c.add_argument("--darkhorse-reused-count", type=int, default=0, help="黑马复用条数（未提供 ID 时使用）")
    c.add_argument("--final-total", type=int, required=True, help="最终内核观点总条数（去重后）")
    c.add_argument("--comment-ids", default="", help="TOP 评论观点 ID（逗号分隔，仅提示不计入分子）")
    c.add_argument("--comment-count", type=int, default=0, help="TOP 评论条数（未提供 ID 时使用）")
    c.add_argument("--json", action="store_true", help="输出机器可读 JSON")

    args = parser.parse_args()
    passed, result = check(args)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result))

    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
