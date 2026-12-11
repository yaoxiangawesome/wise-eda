#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""calc.py — 硬件设计的确定性计算（先算后画，对应 SKILL.md 的 R3）

用法:
    python calc.py trace 1.5                 # 1.5A 需要多宽的线
    python calc.py trace 2 --layer inner --copper 1
    python calc.py ldo 5 1.8 0.3             # 5V 降到 1.8V，300mA 会多烫
    python calc.py via 3                     # 3A 要几个过孔
    python calc.py divider 3.3 0.8 10        # 3.3V 输出，Vref 0.8V，下臂 10k

依据:
    线宽 —— IPC-2221 载流公式  A = (I / (k·ΔT^0.44))^(1/0.725)，A 单位 mil²
    过孔 —— 0.3mm 孔径 1oz 镀铜约 1A/孔（工程经验值，留 50% 余量）
    温升 —— Tj = Ta + P·Rθja
"""
import argparse
import math
import sys

COPPER_UM = {"0.5": 17.5, "1": 35.0, "2": 70.0}
K_EXT, K_INT = 0.048, 0.024


def mm(mil):
    return mil * 0.0254


def cmd_trace(a):
    thick_um = COPPER_UM[str(a.copper)]
    thick_mil = thick_um / 25.4
    k = K_INT if a.layer == "inner" else K_EXT
    area = (a.current / (k * (a.dtemp ** 0.44))) ** (1 / 0.725)
    w_mil = area / thick_mil
    w_mm = mm(w_mil)
    rec = w_mm * 1.5
    print(f"电流 {a.current}A / {a.copper}oz / {a.layer} / 允许温升 {a.dtemp}℃")
    print(f"  IPC-2221 最小线宽 : {w_mil:.1f} mil = {w_mm:.2f} mm")
    print(f"  推荐值(+50% 余量) : {rec:.2f} mm")
    if a.current >= 1:
        print(f"  建议: 超过 1A 优先铺铜，走线只做连接")
    return 0


def cmd_ldo(a):
    p = (a.vin - a.vout) * a.iout
    tj = a.tamb + p * a.rthja
    print(f"LDO: {a.vin}V -> {a.vout}V @ {a.iout*1000:.0f}mA")
    print(f"  压差      : {a.vin - a.vout:.2f} V")
    print(f"  自身功耗  : {p:.2f} W")
    print(f"  估算结温  : {tj:.1f} ℃  (Ta={a.tamb}℃, Rθja={a.rthja}℃/W)")
    if a.vin - a.vout < 0.3:
        print("  ⚠ 压差过小，确认这是 LDO 不是 DCDC，且查 dropout 曲线")
    if p > 0.5:
        if a.rthja <= 100:
            print(f"  ⚠ 功耗 {p:.2f}W，靠散热焊盘+铜皮撑，确认铜面积够不够")
        else:
            print(f"  ⚠ 功耗 {p:.2f}W，SOT-23 级封装撑不住，换 SOT-223 或改 DCDC")
    if p > 1.0:
        print("  ➜ 超过 1W 一律改 DCDC，LDO 在这里没有胜算")
    if tj > 100:
        print("  ❌ 结温超 100℃，必须改方案")
    elif tj > 85:
        print("  ⚠ 结温偏高，加铜皮散热或降电流")
    else:
        print("  ✅ 热设计可接受")
    if p > 0.3 and a.vout < a.vin * 0.6:
        print(f"  提示: 同样条件下 DCDC 效率按 90% 算，功耗约 {a.vout*a.iout/0.9 - a.vout*a.iout:.2f}W")
    return 0


def cmd_via(a):
    per = 1.0
    n = max(1, math.ceil(a.current / per * 1.5))
    print(f"电流 {a.current}A -> 0.3mm 孔径过孔（1oz 镀铜）")
    print(f"  按 1A/孔 + 50% 余量 : {n} 个")
    print(f"  建议分散布置，不要并排挤在一处")
    return 0


def cmd_divider(a):
    if a.vref <= 0 or a.vout <= a.vref:
        print("❌ 输出电压必须大于 Vref", file=sys.stderr)
        return 2
    r_top = a.r_bottom * (a.vout / a.vref - 1)
    i = a.vref / (a.r_bottom * 1000) * 1000
    print(f"分压: Vout={a.vout}V, Vref={a.vref}V, 下臂 R2={a.r_bottom}k")
    print(f"  上臂 R1 = {r_top:.2f} kΩ")
    print(f"  分压电流 ≈ {a.vout/((r_top+a.r_bottom)*1000)*1000:.3f} mA")
    print(f"  提示: 分压电流建议 10µA~100µA；太大费电，太小易受噪声影响")
    return 0


def main():
    ap = argparse.ArgumentParser(description="硬件设计计算器")
    sub = ap.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("trace", help="按电流算线宽")
    t.add_argument("current", type=float)
    t.add_argument("--copper", default="1", choices=list(COPPER_UM))
    t.add_argument("--layer", default="outer", choices=["outer", "inner"])
    t.add_argument("--dtemp", type=float, default=10.0)
    t.set_defaults(func=cmd_trace)

    l = sub.add_parser("ldo", help="LDO 功耗与温升")
    l.add_argument("vin", type=float)
    l.add_argument("vout", type=float)
    l.add_argument("iout", type=float, help="安培")
    l.add_argument("--rthja", type=float, default=60.0, help="封装热阻，SOT-23≈250, SOT-223≈60")
    l.add_argument("--tamb", type=float, default=25.0)
    l.set_defaults(func=cmd_ldo)

    v = sub.add_parser("via", help="按电流算过孔数")
    v.add_argument("current", type=float)
    v.set_defaults(func=cmd_via)

    d = sub.add_parser("divider", help="反馈分压电阻")
    d.add_argument("vout", type=float)
    d.add_argument("vref", type=float)
    d.add_argument("r_bottom", type=float, help="下臂电阻，单位 kΩ")
    d.set_defaults(func=cmd_divider)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
