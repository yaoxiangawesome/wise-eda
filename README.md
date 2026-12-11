# Wise EDA

一个可移植的硬件设计 Agent 技能：从**需求冻结**到**下单打板**，管原理图、选型（成本 + 焊接难度）、布局布线、嘉立创可制造性，以及带脚本的自验证闭环。

它解决的问题不是"教 AI 点软件"，而是让 AI 在硬件设计里**不跳步、不臆断、说得清依据**。

当前版本 **v1.1**。

---

## 一、三个设计原则

1. **性价比优先**：每颗料按真实价格和在库状态选，用户已有库存要折进去。没查过实时页面的价格必须标 `ESTIMATE`，不许当事实。
2. **焊得动优先**：这块板是给人焊的。默认 0603，默认 SOT-23/SOP，QFN 和 0.4mm 座子要有理由才上。
3. **打样成本可控**：从第一笔草图就画在 100×100mm 以内、双层、常规工艺的框里，而不是画完再想办法省。

---

## 二、目录结构

```
wise-eda/
├── SKILL.md                     主文件：六道关卡、8 条硬规则、完整工作流
├── README.md                    本文件
├── AGENTS.md / CLAUDE.md / GEMINI.md   各平台入口指针
├── .claude-plugin/plugin.json   Claude Code 插件清单
├── .codex-plugin/plugin.json    Codex / GPT 插件清单
├── agents/openai.yaml           OpenAI 风格技能描述
├── references/
│   ├── 01-schematic.md          原理图：命名、最小系统、去耦、ERC
│   ├── 02-layout.md             布局布线：分区、地、差分、晶振、散热
│   ├── 03-manufacturing.md      嘉立创工艺、SMT 收费、DFM、Gerber
│   ├── 04-sourcing.md           选型：封装难度、降额、替代料、成本模型
│   ├── 05-verification.md       自验证三级 + 故障速查
│   ├── 06-toolchain.md          四种执行通道 + 跨 Agent 契约
│   └── 07-case-notes.md         五个真实案例：为什么有这条规则
├── scripts/
│   ├── netcheck.py              网表：单点悬空、短路、孤立电源、拼写近似
│   ├── bomcheck.py              BOM：重号、封装、焊点、SMT 成本
│   └── calc.py                  线宽 / LDO 温升 / 过孔数 / 分压电阻
├── assets/
│   ├── spec-template.md         需求单（G0）
│   ├── review-checklist.md      打板前总检查表
│   ├── order-sheet.md           下单参数表
│   └── bringup-log.md           首板上电记录
├── examples/                    两个可直接跑通的样例 CSV
└── install.ps1                  一键安装
```

---

## 三、安装

### Windows 一键装

```powershell
.\install.ps1 -Target doubao            # 豆包工作（当前用户）
.\install.ps1 -Target claude            # Claude Code 用户级
.\install.ps1 -Target project -ProjectPath "D:\my-board"
.\install.ps1 -Target all               # 全装
```

### 手工装

| 平台 | 目标路径 |
|---|---|
| 豆包 / Doubao Work | `%LOCALAPPDATA%\DoubaoWork\User Data\Default\.doubaowork\agent_mode\workspace\.user_skills\wise-eda\` |
| Claude Code（用户级） | `~/.claude/skills/wise-eda/` |
| Claude Code（项目级） | `<repo>/.claude/skills/wise-eda/` |
| Trae | `<项目>/.trae/skills/wise-eda/` + 项目根 `AGENTS.md` |
| Codex / GPT | 项目根放 `AGENTS.md`，指向本目录 |
| Gemini CLI | 项目根放 `GEMINI.md`（已内置） |
| WorkBuddy / 其他 | 放进 skills 目录，`SKILL.md` 在根 |
| 纯对话兜底 | 把 `SKILL.md` 贴进对话开头 |

**豆包的技能列表在开会话时读取，装完要新开一轮对话。**

---

## 四、怎么用

正常说人话：

- 「Wise EDA，帮我做一块 ESP32-P4 转 Touch Bar 的转接板，双层，预算 100 以内」
- 「这个原理图帮我查一遍有没有断网」
- 「这颗 LDO 会不会太烫」
- 「我这块板能不能下单了」

它会先问三句：**现在第几关 / 上一关证据在哪 / 这一关产出哪个文件**。

```
G0 需求冻结 → G1 原理图（ERC+网表） → G2 选型与封装
→ G3 布局 → G4 布线 → G5 可制造与下单
```

---

## 五、三个脚本

### 1. 网表检查

```bash
python scripts/netcheck.py design/netlist.csv -o design/netcheck-report.md
```

抓：单点悬空、同一引脚挂多网、电源网络孤立、两网络名只差一个字符（拼写断网）。

### 2. BOM 检查与成本

```bash
python scripts/bomcheck.py design/bom.csv --boards 5 --smt standard --pcb-price 30
```

算：位号重复、封装错配、焊点数、元件费、SMT 报价（50 工程费 + 0.01/焊点 + 20/扩展库）。传 `--smt economic` 会检查 0.4mm 间距器件是否违反经济型限制。

### 3. 硬件计算器

```bash
python scripts/calc.py trace 2.5                 # 2.5A 要多宽的线（IPC-2221）
python scripts/calc.py trace 3 --layer inner     # 内层
python scripts/calc.py ldo 5 1.8 0.3 --rthja 250 # 功耗与结温
python scripts/calc.py via 3                     # 3A 要几个过孔
python scripts/calc.py divider 3.3 0.8 10        # 反馈分压
```

样例数据在 `examples/`，拉下来直接能跑。

---

## 六、和 easyeda-api 的分工

| | `easyeda-api` | `wise-eda` |
|---|---|---|
| 定位 | 执行层（怎么操作软件） | 决策层（怎么设计、怎么验） |
| 内容 | API 参考、桥接服务 | 关卡、规则、脚本、报告 |

探测桥接：

```bash
curl -s http://localhost:49620/health
# {"service":"easyeda-bridge","status":"ok","edaConnected":true}
```

只装本技能，走指令单或文件级通道也能干活。

---

## 七、哪些是真数字

落在 `references/03-manufacturing.md`，来自嘉立创公开工艺页与 SMT 帮助文档：

- 单双面最小线宽/线距 5/5mil（极限 4/4mil），四层 3.5/3.5mil
- 单双面最小过孔 0.3/0.5~0.6mm，四六层 0.2/0.45mm
- 字符线宽 ≥0.15mm、高 ≥1mm、离焊盘 ≥0.15mm
- SMT：工程费 50、焊点 0.01/点、钢网 0、扩展库 20/种、手焊 20+0.2/点
- 经济型不接 <0402、IC 间距 <0.4mm、BGA 球距 <0.5mm

**价格会变，工艺能力不会。** 报价前看实时页面；工艺参数直接当规则用。

---

## 八、参考与致谢

结构参考了 GitHub 上几个开源技能，借鉴点：

| 仓库 | 借鉴 |
|---|---|
| `easyeda/easyeda-api-skill`（官方，1.3k★） | 技能与桥接服务分离；作为执行层配合 |
| `daishuge/pcb-skill`（MIT） | 三原则表述、`references/01..07` 编号、环境预检前置 |
| `Keitark/pcba-design-skills` | 阶段门、成本感知替代、`agents/openai.yaml` |
| `aklofas/kicad-happy`（2k★） | 多平台清单（`.claude-plugin` / `.codex-plugin` / `GEMINI.md`） |
| `hminhphi/kicad-pcb-workflow` | 把踩坑沉淀成 lessons，每个检查配可执行脚本 |

没有抄代码，只借组织方式；正文按国内嘉立创工艺和手焊场景重写。

---

## 九、变更记录

**v1.1**
- 更名 Wise EDA（原名 pcb-design）
- 新增 `scripts/calc.py`（线宽 / LDO 温升 / 过孔 / 分压）
- 新增 `references/07-case-notes.md`（五个真实案例）
- 新增 `assets/bringup-log.md`（首板上电记录）
- 修正 `--smt` 参数拼写

**v1.0** 初版：六道关卡 + 8 条硬规则 + netcheck/bomcheck + 三个模板

---

MIT License
