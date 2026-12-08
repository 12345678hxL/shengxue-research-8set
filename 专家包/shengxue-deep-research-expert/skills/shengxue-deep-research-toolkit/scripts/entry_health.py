#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""12 位固定调研对象「入口健康度」台账工具。

用途：把「主页链接失效 / 未登录态反爬」这类入口问题从口头说明变成可核算的台账，
保证 12 位对象长期可动态读取——哪一位连续两轮读不到，脚本会直接告警，
而不是靠人回忆上一轮发生了什么。

用法：
    python3 entry_health.py record --round 2026-12-03_11 --account "费老师升学大招" \
        --entry "实名站内搜索" --status degraded --note "只到账号级"
    python3 entry_health.py report
    python3 entry_health.py report --round 2026-12-03_11
    python3 entry_health.py init

状态枚举：
    ok        本轮读到作品级数据（标题/日期/读数至少两项）
    degraded  只读到账号级（粉丝/获赞/简介），无作品级
    blocked   入口完全不可用（反爬壳/404/账号同一性未证）
    skip      本轮未查（须在 note 写明原因，连续两轮 skip 视同 blocked）

退出码：0 正常（无告警或仅有 degraded 提示）；1 存在告警（连续两轮非 ok）。
"""

import argparse
import io
import json
import os
import sys

ROSTER = [
    "爱豆讲升学规划",
    "费老师升学大招",
    "吕品的家长学院",
    "冯前程家长圈",
    "环球浙观",
    "高考百事通卢老师",
    "郭老师讲就业",
    "框框看升学",
    "赵柏源｜高考就业前瞻规划",
    "嘉靖学长-只讲干货",
    "湖北凯途升学（姜老师）",
    "中衡博+（中衡博士）",
]

STATUSES = ("ok", "degraded", "blocked", "skip")
DEFAULT_DATA = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))),
    "..", "..", "..", "..",
)


def resolve_data_path(explicit):
    if explicit:
        return os.path.abspath(explicit)
    # 工作区相对路径优先，其次退回脚本同级目录
    candidates = [
        "D:/升学短视频自媒体热点/2026-11-30-16-33-19/选题数据池/入口健康台账.json",
    ]
    for c in candidates:
        d = os.path.dirname(c)
        if os.path.isdir(d):
            return c
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry-health.json")


def load(path):
    if not os.path.exists(path):
        return {"version": 1, "rounds": []}
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_init(args):
    path = resolve_data_path(args.data)
    save(path, {"version": 1, "rounds": []})
    print("已初始化入口健康台账: %s" % path)
    print("覆盖对象 %d 位: %s" % (len(ROSTER), "、".join(ROSTER)))
    return 0


def cmd_record(args):
    if args.status not in STATUSES:
        print("状态非法: %s（允许 %s）" % (args.status, "/".join(STATUSES)))
        return 1
    if args.account not in ROSTER:
        print("对象不在 12 位固定清单内: %s" % args.account)
        print("如确需扩位，须先获用户授权改清单，不得在本台账自行新增。")
        return 1
    path = resolve_data_path(args.data)
    data = load(path)
    rounds = data.setdefault("rounds", [])
    idx = None
    for i, r in enumerate(rounds):
        if r.get("round") == args.round:
            idx = i
            break
    if idx is None:
        rounds.append({"round": args.round, "items": []})
        idx = len(rounds) - 1
    items = rounds[idx].setdefault("items", [])
    entry = {
        "account": args.account,
        "entry": args.entry,
        "status": args.status,
        "note": args.note or "",
    }
    replaced = False
    for i, it in enumerate(items):
        if it.get("account") == args.account:
            items[i] = entry
            replaced = True
            break
    if not replaced:
        items.append(entry)
    save(path, data)
    print("%s %s | 入口=%s | 状态=%s | %s" % (
        "已更新" if replaced else "已记录", args.round, args.entry, args.status,
        args.note or ""))
    return 0


def cmd_report(args):
    path = resolve_data_path(args.data)
    data = load(path)
    rounds = sorted(data.get("rounds", []), key=lambda r: r.get("round", ""))
    if not rounds:
        print("台账为空，先用 record 记录本轮结果。")
        return 0

    latest = rounds[-1]
    prev = rounds[-2] if len(rounds) > 1 else None
    print("最新轮次: %s（历史轮次 %d 个）" % (latest.get("round"), len(rounds)))
    print("")

    cur = {it["account"]: it for it in latest.get("items", [])}
    old = {it["account"]: it for it in (prev or {}).get("items", [])}

    missing = [a for a in ROSTER if a not in cur]
    alerts = []

    print("%-26s %-10s %-14s %s" % ("账号", "状态", "入口", "说明"))
    print("-" * 78)
    for a in ROSTER:
        it = cur.get(a)
        if not it:
            print("%-26s %-10s %-14s %s" % (a, "未记录", "-", "本轮未覆盖"))
            continue
        flag = ""
        st = it.get("status")
        pst = (old.get(a) or {}).get("status")
        if st in ("degraded", "blocked", "skip") and pst in ("degraded", "blocked", "skip"):
            flag = "  <= 告警：连续两轮非 ok"
            alerts.append((a, pst, st))
        print("%-26s %-10s %-14s %s%s" % (a, st, it.get("entry", "-"),
                                          it.get("note", ""), flag))

    print("")
    if missing:
        print("未覆盖 %d 位: %s" % (len(missing), "、".join(missing)))
        print("按清单要求，未覆盖须在自检栏说明原因，禁静默跳过。")
    if alerts:
        print("告警 %d 位（连续两轮非 ok）:" % len(alerts))
        for a, pst, st in alerts:
            print("  - %s：上轮 %s → 本轮 %s，须换入口或请用户端协助" % (a, pst, st))
        return 1
    print("无连续两轮告警。")
    return 0


def build_parser():
    p = argparse.ArgumentParser(description="12 位固定调研对象入口健康度台账")
    sub = p.add_subparsers(dest="cmd")

    pi = sub.add_parser("init", help="初始化空台账")
    pi.add_argument("--data", default=None)
    pi.set_defaults(func=cmd_init)

    pr = sub.add_parser("record", help="记录一位对象本轮读取状态")
    pr.add_argument("--round", required=True, help="轮次标识，如 2026-12-03_11")
    pr.add_argument("--account", required=True)
    pr.add_argument("--entry", required=True,
                    help="主页链接/实名站内搜索/作品直链/话题合集/投递素材")
    pr.add_argument("--status", required=True, help="ok/degraded/blocked/skip")
    pr.add_argument("--note", default="")
    pr.add_argument("--data", default=None)
    pr.set_defaults(func=cmd_record)

    pp = sub.add_parser("report", help="输出本轮覆盖与告警")
    pp.add_argument("--round", default=None, help="仅用于展示，默认取最新轮")
    pp.add_argument("--data", default=None)
    pp.set_defaults(func=cmd_report)
    return p


def main(argv):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
