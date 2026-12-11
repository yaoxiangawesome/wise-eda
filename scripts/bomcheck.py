#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bomcheck.py — BOM 位号/封装/焊点/成本检查（PCB 设计自验证第一级）

用法:
    python bomcheck.py bom.csv [--boards 5] [--smt standard|economic|hand|none]
                               [--pcb-price 30] [--loss 0.08] [-o report.md]

输入 CSV 列（列名大小写不敏感，支持中文别名）:
    ref, value, footprint, qty, unit_price, lcsc, type, nc, alt, note, pins

    ref        位号，如 R1 / C12 / U3 / J2（可用 ; 或 , 分隔多个，如 R1;R2;R3）
    qty        数量，留空则按 ref 数量推断
    unit_price 单价（元）
    type       basic / extended / nc
    nc         NC 表示不贴
    pins       可选，该器件焊点数；留空按封装推断

退出码: 0 = 无 ERROR, 1 = 有 ERROR, 2 = 输入错误
"""
import argparse
import csv
import re
import sys
from collections import Counter, defaultdict

ALIASES = {
    "ref": ("ref", "位号", "reference", "designator", "refdes", "元件位号"),
    "value": ("value", "值", "型号", "规格", "part", "mpn"),
    "footprint": ("footprint", "封装", "package", "pcb footprint"),
    "qty": ("qty", "数量", "quantity", "count"),
    "unit_price": ("unit_price", "单价", "price", "价格"),
    "lcsc": ("lcsc", "立创编号", "供应商编号"),
    "type": ("type", "类型", "库", "library"),
    "nc": ("nc", "不贴", "dnp"),
    "alt": ("alt", "替代", "替代料", "alternative"),
    "note": ("note", "备注", "说明"),
    "pins": ("pins", "焊点", "焊点数", "joints"),
}

PASSIVE_PKG = re.compile(r"(0201|0402|0603|0805|1206|1210|1812|2010|2512)")
IC_PKG = re.compile(r"(SOT|SOP|SOIC|MSOP|TSSOP|SSOP|QFN|DFN|QFP|LQFP|BGA|DIP|TO-\d+)",
                    re.IGNORECASE)
CONN_PKG = re.compile(r"(HDR|CONN|DF40|AA07|AFA07|FPC|TYPE-C|USB|排针|座|1\s*[X×]\s*\d)",
                      re.IGNORECASE)
REF_RE = re.compile(r"^[A-Za-z]{1,4}\d+[A-Za-z]?$")

FINE_PITCH = re.compile(r"(0\.4(?!\d)|DF40|AA07|AFA07|0\.35)", re.IGNORECASE)


def pick(fieldnames, key):
    low = {f.strip().lower(): f for f in fieldnames if f}
    for c in ALIASES[key]:
        if c.lower() in low:
            return low[c.lower()]
    return None


def load(path):
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                return list(csv.DictReader(fh))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"[ERR] 无法解码文件: {path}")


def split_refs(raw):
    if not raw:
        return []
    parts = re.split(r"[;,，、\s]+", raw.strip())
    return [p for p in parts if p]


def est_pins(fp, ref_prefix, explicit):
    if explicit:
        try:
            return int(float(explicit))
        except ValueError:
            pass
    s = (fp or "").upper()
    if not s:
        return 2
    m = PASSIVE_PKG.search(s)
    if m:
        return 2
    if "SOT" in s:
        m6 = re.search(r"SOT[-_ ]?23[-_ ]?6", s)
        if m6:
            return 6
        m5 = re.search(r"SOT[-_ ]?23[-_ ]?5", s)
        if m5:
            return 5
        if "SOT-223" in s or "SOT223" in s:
            return 4
        return 3
    if "QFN" in s or "DFN" in s:
        n = re.search(r"(QFN|DFN)[-_ ]?(\d+)", s)
        if n:
            return int(n.group(2)) + 1  # 中间散热焊盘
        return 8
    if "TSSOP" in s or "SSOP" in s or "MSOP" in s or "SOP" in s or "SOIC" in s:
        n = re.search(r"(\d+)$", s) or re.search(r"[-_ ](\d+)", s)
        if n:
            return int(n.group(1))
        return 8
    if "QFP" in s:
        n = re.search(r"(\d+)", s.replace("LQFP", "").replace("QFP", ""))
        if n:
            return int(n.group(1))
        return 48
    if "BGA" in s:
        n = re.search(r"(\d+)", s)
        return int(n.group(1)) if n else 100
    m = re.search(r"1\s*[X×]\s*(\d+)", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*P(?:IN)?\b", s)
    if m and int(m.group(1)) <= 200:
        return int(m.group(1))
    m = re.search(r"[-_ ](\d{2})[-_ ]", s)
    if m and 2 <= int(m.group(1)) <= 200:
        return int(m.group(1))
    return 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bom")
    ap.add_argument("--boards", type=int, default=5)
    ap.add_argument("--smt", choices=["standard", "economic", "hand", "none"], default="standard")
    ap.add_argument("--pcb-price", type=float, default=0.0, help="整批 PCB 打样总价（元）")
    ap.add_argument("--loss", type=float, default=0.08, help="元件损耗率，默认 0.08")
    ap.add_argument("-o", "--out", default="")
    args = ap.parse_args()

    rows = load(args.bom)
    if not rows:
        print("[ERR] BOM 为空", file=sys.stderr)
        return 2

    fmap = {k: pick(rows[0].keys(), k) for k in ALIASES}
    if not fmap["ref"]:
        print(f"[ERR] 缺少位号列。检测到的列: {list(rows[0].keys())}", file=sys.stderr)
        return 2

    errors, warns = [], []
    refs = Counter()
    pkg_by_prefix = defaultdict(Counter)
    total_pins = 0
    parts_cost = 0.0
    ext_species = set()
    nc_count = 0
    no_alt = []
    fine_pitch = []
    items = []

    for r in rows:
        raw_ref = r.get(fmap["ref"]) or ""
        ref_list = split_refs(raw_ref)
        if not ref_list:
            warns.append("有一行没有位号，已跳过")
            continue

        fp = (r.get(fmap["footprint"]) or "").strip() if fmap["footprint"] else ""
        val = (r.get(fmap["value"]) or "").strip() if fmap["value"] else ""
        typ = ((r.get(fmap["type"]) or "").strip().lower()) if fmap["type"] else ""
        ncflag = ((r.get(fmap["nc"]) or "").strip().upper()) if fmap["nc"] else ""
        is_nc = typ == "nc" or ncflag in ("NC", "DNP", "不贴", "X")
        price = 0.0
        if fmap["unit_price"]:
            try:
                price = float(str(r.get(fmap["unit_price"]) or "0").replace("¥", "").strip() or 0)
            except ValueError:
                warns.append(f"{ref_list[0]}: 单价无法解析，按 0 计")

        try:
            qty = int(float(r.get(fmap["qty"]) or len(ref_list)))
        except ValueError:
            qty = len(ref_list)

        explicit_pins = r.get(fmap["pins"]) if fmap["pins"] else None

        valid_refs = []
        for ref in ref_list:
            if not REF_RE.match(ref):
                warns.append(f"位号格式可疑，已跳过: `{ref}`（应形如 R1 / C12 / U3）")
                continue
            valid_refs.append(ref)
            refs[ref] += 1
            prefix = re.match(r"[A-Za-z]+", ref)
            prefix = prefix.group(0).upper() if prefix else "?"
            if fp:
                pkg_by_prefix[prefix][fp] += 1

            if not fp:
                errors.append(f"{ref}: 没有封装")

            if fp:
                if prefix in ("R", "C", "L") and IC_PKG.search(fp):
                    warns.append(f"{ref}: 阻容器件用了 IC 封装 `{fp}`，确认不是填错")
                if prefix in ("U", "IC") and PASSIVE_PKG.search(fp) and not IC_PKG.search(fp):
                    warns.append(f"{ref}: IC 位号用了贴片阻容封装 `{fp}`，确认不是填错")
                if prefix in ("J", "P", "CN") and not CONN_PKG.search(fp):
                    warns.append(f"{ref}: 连接器位号用了 `{fp}`，确认封装类型")
                if FINE_PITCH.search(fp):
                    fine_pitch.append(f"{ref} ({fp})")

            if is_nc:
                nc_count += 1

        if valid_refs and not is_nc:
            qty_eff = qty if qty else len(valid_refs)
            prefix0 = (re.match(r"[A-Za-z]+", valid_refs[0]).group(0).upper()
                       if re.match(r"[A-Za-z]+", valid_refs[0]) else "?")
            total_pins += est_pins(fp, prefix0, explicit_pins) * qty_eff
            parts_cost += price * qty_eff
            if typ == "extended":
                ext_species.add((val or valid_refs[0]).upper())
                if not (r.get(fmap["alt"]) or "").strip():
                    no_alt.append(f"{valid_refs[0]} {val}")

        items.append({"ref": raw_ref, "value": val, "fp": fp, "qty": qty,
                      "price": price, "type": typ, "nc": is_nc})

    for ref, c in refs.items():
        if c > 1:
            errors.append(f"位号重复: {ref} 出现 {c} 次")

    n_ext = len(ext_species)
    if args.smt == "economic" and fine_pitch:
        errors.append("经济型 SMT 不支持 0.4mm 间距器件，但 BOM 里有: "
                      + ", ".join(fine_pitch[:6]))

    points_total = total_pins * args.boards
    if args.smt in ("standard", "economic"):
        smt_eng, smt_rate = 50.0, 0.01
    elif args.smt == "hand":
        smt_eng, smt_rate = 20.0, 0.2
    else:
        smt_eng, smt_rate = 0.0, 0.0

    smt_total = smt_eng + points_total * smt_rate + n_ext * 20.0 if args.smt != "none" else 0.0
    parts_total = parts_cost * args.boards * (1 + args.loss)

    per_board_parts = parts_cost * (1 + args.loss)
    per_board_smt = smt_total / args.boards if args.boards else 0
    per_board_pcb = args.pcb_price / args.boards if args.boards else 0
    per_board = per_board_parts + per_board_smt + per_board_pcb

    L = []
    L.append("# BOM 检查报告\n")
    L.append(f"- 文件: `{args.bom}`")
    L.append(f"- 行数: {len(items)} / 位号数: {len(refs)} / 不贴: {nc_count}")
    L.append(f"- 总焊点: **{total_pins}**/片，{points_total}（{args.boards} 片）")
    L.append(f"- 扩展库种类: **{n_ext}**")
    L.append(f"- **ERROR: {len(errors)}** / WARNING: {len(warns)}\n")

    if errors:
        L.append("## ERROR\n")
        for e in errors:
            L.append(f"- {e}")
        L.append("")

    if warns:
        L.append("## WARNING\n")
        for w in warns:
            L.append(f"- {w}")
        L.append("")

    L.append("## 封装分布\n")
    L.append("| 位号前缀 | 封装 | 数量 |")
    L.append("|---|---|---|")
    for prefix in sorted(pkg_by_prefix):
        for fp, c in pkg_by_prefix[prefix].most_common():
            L.append(f"| {prefix} | `{fp}` | {c} |")
    L.append("")

    L.append("## 成本核算\n")
    L.append(f"- 元件费/片（含损耗 {args.loss:.0%}）: **¥{per_board_parts:.2f}**")
    L.append(f"- SMT 分摊/片（{args.smt}）: **¥{per_board_smt:.2f}**")
    L.append(f"- PCB 分摊/片: **¥{per_board_pcb:.2f}**")
    L.append(f"- **单板合计: ¥{per_board:.2f}**（{args.boards} 片）\n")
    L.append("| 项目 | 金额 |")
    L.append("|---|---|")
    L.append(f"| 工程费 | ¥{smt_eng:.2f} |")
    L.append(f"| 焊点费（{points_total} × {smt_rate}） | ¥{points_total * smt_rate:.2f} |")
    L.append(f"| 扩展库换料（{n_ext} × 20） | ¥{n_ext * 20.0:.2f} |")
    L.append(f"| SMT 小计 | ¥{smt_total:.2f} |")
    L.append(f"| 元件（整批） | ¥{parts_total:.2f} |")
    L.append(f"| PCB（整批） | ¥{args.pcb_price:.2f} |")
    L.append(f"| **整批合计** | **¥{smt_total + parts_total + args.pcb_price:.2f}** |")
    L.append("")

    if fine_pitch:
        L.append("## 精细间距提醒\n")
        L.append("以下器件的间距吃紧，**不要走经济型**，首板建议 SMT 或准备显微镜：\n")
        for f in fine_pitch:
            L.append(f"- {f}")
        L.append("")

    if no_alt:
        L.append("## 无替代料的扩展库器件\n")
        for f in no_alt:
            L.append(f"- {f}")
        L.append("")

    L.append("## 结论\n")
    if errors:
        L.append(f"❌ {len(errors)} 项 ERROR，修完再报价。")
    else:
        L.append("✅ 无 ERROR。G2 的 BOM 检查项通过；下一步核对封装实物尺寸。")

    text = "\n".join(L)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"[OK] 报告已写入 {args.out}")
    print(text)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
