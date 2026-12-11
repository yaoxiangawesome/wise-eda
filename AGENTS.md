# wise-eda（Agent 入口）

本目录是一个可移植的 Agent Skill。**开始任何硬件设计任务前，先完整读 `SKILL.md`。**

## 何时使用

用户提到：原理图、PCB、画板、改板、打样、打板、嘉立创、立创EDA、EasyEDA、KiCad、
BOM、选型、封装、布线、铺铜、DRC、ERC、Gerber、拼板、SMT、贴片、焊接难度。

## 阅读顺序

1. `SKILL.md` —— 六道关卡与硬规则（必读）
2. `references/01-schematic.md` —— 画原理图时
3. `references/02-layout.md` —— 布局布线时
4. `references/03-manufacturing.md` —— 核对工艺/下单时
5. `references/04-sourcing.md` —— 选型与成本时
6. `references/05-verification.md` —— 自验证与调试时
7. `references/06-toolchain.md` —— 接 EDA 工具/跨 agent 交接时

## 脚本

```bash
python scripts/netcheck.py design/netlist.csv -o design/netcheck-report.md
python scripts/bomcheck.py design/bom.csv --boards 5 --smt standard -o design/bom-report.md
```

## 硬约束

- 不许跳关卡（G0→G5）
- 没说清的数字标 ESTIMATE，不许当事实
- 名字带 Mockup 的封装不许打板
- 交付前四项检查（ERC/DRC/netcheck/bomcheck）必须全过