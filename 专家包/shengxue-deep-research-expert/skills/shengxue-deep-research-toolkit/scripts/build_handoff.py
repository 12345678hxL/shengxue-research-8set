#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""深研→老周数据包交接脚本（create / list / consume）。

协议见 references/handoff-protocol.md。
标识符一律英文，中文仅用于注释与输出文案。
"""

import argparse
import datetime
import json
import os
import re
import sys


REQUIRED_AUTO_READ = ["爆款来源", "核心主题", "最终热门观点", "高赞用户痛点", "趋势分析"]
REQUIRED_AUTO_IDENTIFY = ["最热升学赛道", "家长最高焦虑点", "最新政策变化"]
REQUIRED_GATE = ["借鉴率百分比", "限取达标", "借鉴率达标", "通过"]
REQUIRED_RECONSTRUCT = ["打散要求", "原创要求", "规避查重"]
REQUIRED_CANDIDATE = ["编号", "选题", "人群", "分数段", "落地动作", "常青理由"]
REQUIRED_TARGETING = ["人设适配统计", "双池", "候选选题"]
FORBIDDEN_ABSOLUTE_CLAIMS = ["完全规避", "100%通过", "百分百通过"]


def check_targeting(data):
    """人设定向字段校验（#190）。缺失仅告警以兼容旧包；存在则校验结构。"""
    errors = []
    warnings = []
    targeting = data.get("targeting")
    if not isinstance(targeting, dict):
        warnings.append(
            "缺少 targeting 人设定向字段（#190）：下游仍可消费，但视为定向缺失，"
            "须在自检记录中说明原因")
        return errors, warnings

    for key in REQUIRED_TARGETING:
        if key not in targeting:
            errors.append("targeting 缺少: %s" % key)

    stats = targeting.get("人设适配统计")
    if isinstance(stats, dict):
        for band in ("A", "B", "C", "D"):
            if band not in stats:
                warnings.append("人设适配统计缺少 %s 档计数" % band)
    elif stats is not None:
        errors.append("targeting.人设适配统计 必须是对象")

    pools = targeting.get("双池")
    if isinstance(pools, dict):
        high_n = pools.get("高中池条数")
        uni_n = pools.get("大学池条数")
        if uni_n == 0 and not pools.get("大学池告警"):
            warnings.append("大学池为 0 但未标大学池告警：须写明补采计划并置 大学池告警=true")
        if isinstance(high_n, int) and high_n < 3:
            warnings.append("高中池 A/B 档不足 3 条（当前 %s 条），A 档可能不足" % high_n)

    candidates = targeting.get("候选选题")
    if isinstance(candidates, list):
        if len(candidates) > 5:
            errors.append("候选选题 %d 条，超过单轮上限 5 条（防下游选择瘫痪）" % len(candidates))
        for idx, item in enumerate(candidates, 1):
            if not isinstance(item, dict):
                errors.append("候选选题第 %d 条不是对象" % idx)
                continue
            missing = [
                key for key in REQUIRED_CANDIDATE
                if key not in item or item.get(key) in (None, "")
            ]
            if missing:
                errors.append("候选选题第 %d 条缺少字段: %s" % (idx, "、".join(missing)))
            if re.search(r"\d{3}\s*分", str(item.get("选题", ""))):
                warnings.append(
                    "候选选题第 %d 条疑含当年分数线表述：B 方案只讲逻辑结构、不引当年分数" % idx)
    return errors, warnings


def check_fields(data):
    """校验必填字段与闸门结果，返回 (errors, warnings)。"""
    errors = []
    warnings = []
    for key in ["packet_id", "generated_at", "trigger_slot", "status"]:
        if key not in data or data.get(key) in (None, ""):
            errors.append("缺少必填字段: %s" % key)

    auto_read = data.get("auto_read") or {}
    for key in REQUIRED_AUTO_READ:
        if key not in auto_read:
            errors.append("auto_read 缺少: %s" % key)

    auto_identify = data.get("auto_identify") or {}
    for key in REQUIRED_AUTO_IDENTIFY:
        if key not in auto_identify:
            errors.append("auto_identify 缺少: %s" % key)

    gate = data.get("borrowing_gate") or {}
    for key in REQUIRED_GATE:
        if key not in gate:
            errors.append("borrowing_gate 缺少: %s" % key)
    if gate.get("通过") is not True:
        errors.append("借鉴率闸门未通过，禁止生成交接包")

    reconstruct = data.get("reconstruct") or {}
    for key in REQUIRED_RECONSTRUCT:
        if key not in reconstruct:
            errors.append("reconstruct 缺少: %s" % key)
    claim_text = json.dumps(reconstruct, ensure_ascii=False)
    for claim in FORBIDDEN_ABSOLUTE_CLAIMS:
        if claim in claim_text:
            errors.append("reconstruct 含绝对化承诺: %s（能力边界如实说）" % claim)

    if data.get("status") not in ("ready", "consumed"):
        errors.append("status 只能是 ready 或 consumed")

    target_errors, target_warnings = check_targeting(data)
    errors.extend(target_errors)
    warnings.extend(target_warnings)

    return errors, warnings


def create(args):
    """生成交接包：解析 JSON 内容、校验、幂等落盘。"""
    try:
        data = json.loads(args.json_content)
    except json.JSONDecodeError as exc:
        print("[不通过] JSON 解析失败: %s" % exc)
        return 1

    errors, warnings = check_fields(data)
    for warn in warnings:
        print("[告警] " + warn)
    if errors:
        for err in errors:
            print("[不通过] " + err)
        return 1

    directory = os.path.dirname(os.path.abspath(args.out))
    if directory and not os.path.isdir(directory):
        os.makedirs(directory, exist_ok=True)

    if os.path.exists(args.out) and not args.overwrite:
        print("[不通过] 目标文件已存在，禁止覆盖: %s（如需覆盖加 --overwrite）" % args.out)
        return 1

    if "generated_at" not in data or not data["generated_at"]:
        data["generated_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")

    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)

    print("[通过] 交接包已生成: %s" % args.out)
    print("packet_id=%s status=%s 借鉴率=%s%%" % (
        data.get("packet_id"), data.get("status"),
        (data.get("borrowing_gate") or {}).get("借鉴率百分比")))
    return 0


def list_packets(args):
    """列出可消费包（仅 status=ready），按文件名倒序。"""
    directory = args.dir
    if not os.path.isdir(directory):
        print("[提示] 目录不存在: %s" % directory)
        return 0

    ready = []
    for name in sorted(os.listdir(directory), reverse=True):
        if not name.endswith(".json"):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (json.JSONDecodeError, OSError) as exc:
            print("[跳过] %s: %s" % (name, exc))
            continue
        if data.get("status") == "ready":
            ready.append(path)

    if not ready:
        print("[提示] 无待消费数据包。")
        return 0

    print("=== 待消费数据包（最新在前） ===")
    for path in ready:
        print(path)
    return 0


def consume(args):
    """标记包为已消费，幂等。"""
    if not os.path.exists(args.file):
        print("[不通过] 文件不存在: %s" % args.file)
        return 1

    try:
        with open(args.file, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError as exc:
        print("[不通过] JSON 解析失败: %s" % exc)
        return 1

    if data.get("status") == "consumed":
        print("[提示] 该包已消费（%s），无需重复。" % data.get("consumed_at"))
        return 0

    data["status"] = "consumed"
    data["consumed_by"] = args.consumer
    data["consumed_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")

    with open(args.file, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)

    print("[通过] 已标记消费: %s by %s" % (args.file, args.consumer))
    return 0


def main():
    parser = argparse.ArgumentParser(description="深研→老周数据包交接脚本")
    sub = parser.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create", help="生成交接包（校验字段与闸门）")
    c.add_argument("--out", required=True, help="落盘绝对路径")
    c.add_argument("--json-content", required=True, help="JSON 字符串内容")
    c.add_argument("--overwrite", action="store_true", help="允许覆盖已存在文件")

    l = sub.add_parser("list", help="列出待消费数据包")
    l.add_argument("--dir", required=True, help="数据包目录绝对路径")

    m = sub.add_parser("consume", help="标记数据包已消费")
    m.add_argument("--file", required=True, help="数据包绝对路径")
    m.add_argument("--consumer", default="laozhou", help="消费方标识")

    args = parser.parse_args()
    if args.cmd == "create":
        return create(args)
    if args.cmd == "list":
        return list_packets(args)
    if args.cmd == "consume":
        return consume(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
