#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""netcheck.py — 网表连通性检查（PCB 设计自验证第一级）

用法:
    python netcheck.py netlist.csv [-o report.md] [--ignore PREFIX ...]

输入 CSV 必须含三列（列名大小写不敏感，支持中英文别名）:
    net, ref, pin        网络名, 位号, 引脚号/名

检查项:
    1. 单点网络（整个网络只有 1 个落点）        -> ERROR
    2. 同一引脚挂在多个网络上（短路）            -> ERROR
    3. 电源类网络节点数 < 2                     -> ERROR
    4. 只有 2 个节点的网络（可能是断线残留）      -> INFO
    5. 网络名高度相似（拼写差异导致断网）         -> WARNING

退出码: 0 = 无 ERROR, 1 = 有 ERROR, 2 = 输入错误
"""
import argparse
import csv
import difflib
import re
import sys
from collections import defaultdict

NET_KEYS = ("net", "网络", "网络名", "netname", "signal")
REF_KEYS = ("ref", "位号", "reference", "designator", "refdes")
PIN_KEYS = ("pin", "引脚", "管脚", "pinname", "pinnumber")

POWER_RE = re.compile(
    r"^(GND|AGND|PGND|DGND|EARTH|"
    r"\+?\d+V\d*|V\d+P\d+|"
    r"VCC|VDD|VSS|VBUS|VIN|VOUT|VBAT|VDDA|VDDIO|AVDD|DVDD)",
    re.IGNORECASE,
)


def pick(fieldnames, candidates):
    low = {f.strip().lower(): f for f in fieldnames if f}
    for c in candidates:
        if c.lower() in low:
            return low[c.lower()]
    return None


def load(path):
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                rows = list(csv.DictReader(fh))
            return rows
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"[ERR] 无法解码文件: {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist")
    ap.add_argument("-o", "--out", default="")
    ap.add_argument("--ignore", nargs="*", default=[],
                    help="忽略这些前缀的网络（例如 NC_ TEST_）")
    ap.add_argument("--max-fanout", type=int, default=400)
    args = ap.parse_args()

    rows = load(args.netlist)
    if not rows:
        print("[ERR] 网表为空", file=sys.stderr)
        return 2

    fn = pick(rows[0].keys(), NET_KEYS)
    fr = pick(rows[0].keys(), REF_KEYS)
    fp = pick(rows[0].keys(), PIN_KEYS)
    if not (fn and fr and fp):
        print(f"[ERR] 缺少必需列。检测到的列: {list(rows[0].keys())}", file=sys.stderr)
        print("      需要: net, ref, pin", file=sys.stderr)
        return 2

    nets = defaultdict(list)
    pin_to_nets = defaultdict(set)
    skipped = 0
    for r in rows:
        net = (r.get(fn) or "").strip()
        ref = (r.get(fr) or "").strip()
        pin = (r.get(fp) or "").strip()
        if not net or not ref:
            skipped += 1
            continue
        if any(net.upper().startswith(p.upper()) for p in args.ignore):
            skipped += 1
            continue
        nets[net].append((ref, pin))
        pin_to_nets[(ref, pin)].add(net)

    single, power_bad, two_node, multi_net = [], [], [], []
    for net, nodes in nets.items():
        uniq = {(a, b) for a, b in nodes}
        if len(uniq) == 1:
            single.append((net, sorted(uniq)[0]))
        elif len(uniq) == 2:
            two_node.append((net, sorted(uniq)))
        if POWER_RE.match(net) and len(uniq) < 2:
            power_bad.append(net)

    for (ref, pin), ns in pin_to_nets.items():
        if len(ns) > 1:
            multi_net.append((ref, pin, sorted(ns)))

    names = list(nets.keys())
    close_pairs = []
    for i, a in enumerate(names):
        for b in difflib.get_close_matches(a, names[i + 1:], n=3, cutoff=0.88):
            close_pairs.append((a, b))
    # 只保留长度接近、且不是 P/N 配对的情况
    close_pairs = [(a, b) for a, b in close_pairs
                   if not re.sub(r"[_\-]?[PN]$", "", a) == re.sub(r"[_\-]?[PN]$", "", b)]

    err = len(single) + len(power_bad) + len(multi_net)
    big = [(n, len({x for x in v})) for n, v in nets.items()
           if len({x for x in v}) > args.max_fanout]

    L = []
    L.append("# 网表检查报告\n")
    L.append(f"- 文件: `{args.netlist}`")
    L.append(f"- 网络总数: **{len(nets)}**")
    L.append(f"- 引脚落点总数: **{sum(len(v) for v in nets.values())}**")
    L.append(f"- 忽略行: {skipped}")
    L.append(f"- **ERROR: {err}** / WARNING: {len(close_pairs)} / INFO: {len(two_node)}\n")

    if single:
        L.append(f"## ERROR 单点网络（{len(single)}）\n")
        L.append("整个网络只有一个落点，必然是断路或多余标签。逐个确认：要么补连接，要么删掉。\n")
        L.append("| 网络 | 唯一落点 |")
        L.append("|---|---|")
        for net, (ref, pin) in sorted(single):
            L.append(f"| `{net}` | {ref}.{pin} |")
        L.append("")

    if power_bad:
        L.append(f"## ERROR 电源网络孤立（{len(power_bad)}）\n")
        L.append("电源/地网络节点数少于 2，等于没接。\n")
        for n in sorted(set(power_bad)):
            L.append(f"- `{n}`")
        L.append("")

    if multi_net:
        L.append(f"## ERROR 同一引脚挂多个网络（{len(multi_net)}）\n")
        L.append("引脚被两个网络同时占用，等于短路。\n")
        L.append("| 位号.引脚 | 涉及网络 |")
        L.append("|---|---|")
        for ref, pin, ns in sorted(multi_net):
            L.append(f"| {ref}.{pin} | {' / '.join('`'+x+'`' for x in ns)} |")
        L.append("")

    if close_pairs:
        L.append(f"## WARNING 疑似拼写不一致（{len(close_pairs)}）\n")
        L.append("两个网络名只差一两个字符，很可能是打字错误导致的隐性断路。\n")
        for a, b in close_pairs:
            L.append(f"- `{a}`  vs  `{b}`")
        L.append("")

    if two_node:
        L.append(f"## INFO 两点网络（{len(two_node)}）\n")
        L.append("两点网络本身正常（点对点），但如果本该连到多处，就是断线。抽查即可。\n")
        L.append("<details><summary>展开列表</summary>\n")
        for net, nodes in sorted(two_node):
            L.append(f"- `{net}`: " + " ↔ ".join(f"{a}.{b}" for a, b in nodes))
        L.append("\n</details>\n")

    if big:
        L.append(f"## INFO 高扇出网络（>{args.max_fanout}）\n")
        for n, c in sorted(big, key=lambda x: -x[1]):
            L.append(f"- `{n}`: {c} 个落点")
        L.append("")

    L.append("## 结论\n")
    if err == 0:
        L.append("✅ 无 ERROR。G1 的网表检查项通过。")
    else:
        L.append(f"❌ 有 {err} 项 ERROR，**不允许进入布局**。修完重跑。")

    text = "\n".join(L)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"[OK] 报告已写入 {args.out}")
    print(text)
    return 0 if err == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
