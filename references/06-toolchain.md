# 06 工具通道与跨 Agent 交接

## 一、四种执行通道

技能本身不绑工具。开工前先探测，再选通道。

### 通道 A：eda-api 桥接（能力最强）

前提：本机已安装 `easyeda-api` 技能，且桥接服务在跑。

```bash
# 探测
for port in 49620 49621 ... 49629; do curl -s http://localhost:$port/health; done
# 正常返回：{"service":"easyeda-bridge","status":"ok","edaConnected":true,...}
```

- `edaConnected:false` 表示服务在跑但 EDA 客户端没连上 → 让用户开 EDA 并允许连接
- `status:ok` 才能走这条路

能做的事：建工程、放器件、连线、改属性、跑 DRC、导出文件。

### 通道 B：MCP

前提：DCC（豆包/Trae/Codex 等）里配了 EDA 的 MCP（如 jlceda）。

先 `tool_search` 或看 MCP 工具清单，按 schema 调，**不要猜参数**。
MCP 掉线的标准恢复顺序：
1. 停掉 MCP 服务
2. 彻底结束 EDA 进程（任务管理器确认无残留）
3. 重连 MCP
4. EDA 里确认 AI/外部连接开关是开的

### 通道 C：指令单（没有接口时的默认）

输出给人看的操作指令，格式固定：

```markdown
### 步骤 3：放置 J3（15P FPC 座）
1. 器件库搜索 `AFA07-S15ECA-00`，选封装 `FPC-SMD_15P-P1.00`
2. 放置在坐标 (120, 80)，旋转 0°
3. 属性：位号 J3，图层 Top
4. 校验：放大到 400%，确认 1 脚在左侧、金手指朝向板内
→ 完成后截图回传
```

要点：**给坐标、给菜单路径、给校验点，并要求截图验收**。
不要输出"把连接器放好"这种话。

### 通道 D：文件级（完全离线）

直接产出可导入的文件：
- `netlist.csv`（net,ref,pin）— 可人工录入或脚本导入
- `bom.csv`（见 04）
- `placement.csv`（ref,x,y,rotation,side）— 可导入 EDA 的坐标文件格式
- `spec.md` / `power-tree.md` / `review-report.md`

---

## 二、跨 Agent 输入契约

任何 agent 接手这个技能，先向用户确认这七项（缺就问，别猜）：

```yaml
project:
  name: 项目名
  mcu: 主控型号 + 封装
  power_in: 输入电源（USB 5V / DC 12V / 电池）
  interfaces: [连接器型号, 针数, 间距, 同向/反向]
  size_limit: 板子外形上限 mm
  layers: 2 / 4
  budget: 整板目标价
  process: 经济型 / 标准型
  deliverable: 原理图 / 可打板 / 贴好到手 / 开源
```

## 三、跨 Agent 输出契约

固定产出到 `design/` 目录：

```
design/
  spec.md            需求与约束（G0 产物）
  power-tree.md      电源树 + 功耗核算
  netlist.csv        网表
  bom.csv            物料表（含成本）
  placement.csv      布局坐标（可选）
  review-report.md   自验证报告
  order-sheet.md     下单参数
```

**交接话术模板**：

> 项目 X 已到 G3（布局完成，DRC 通过）。产出在 `design/`，未完成项：J2 封装待实物核对。
> 下一步 G4 布线，约束见 `spec.md` 第 3 节。

这样换任何 agent、换任何人接手，都能从文件恢复上下文。

---

## 四、各平台安装路径

| 平台 | 放置位置 | 触发方式 |
|---|---|---|
| **豆包 / Doubao Work** | `...\agent_mode\workspace\.user_skills\wise-eda\` | 会话里提到 PCB/原理图/打板 自动加载 |
| **Claude Code** | `~/.claude/skills/wise-eda/`（用户级）或 `<repo>/.claude/skills/wise-eda/`（项目级） | 技能描述命中即用，也可 `/wise-eda` |
| **Trae** | `<项目>/.trae/skills/wise-eda/`，或在 `AGENTS.md` 里指明路径 | 读 AGENTS.md 后按需加载 |
| **Codex / GPT** | 项目根放 `AGENTS.md` 指向 `wise-eda/SKILL.md` | 读 AGENTS.md |
| **Gemini CLI** | 项目根放 `GEMINI.md` 指向 `wise-eda/SKILL.md` | 读 GEMINI.md |
| **WorkBuddy / 其他** | 把整个目录放进其 skills 目录，保持 `SKILL.md` 在根 | 按 name/description 匹配 |
| **通用兜底** | 直接把 `SKILL.md` 内容贴进对话开头 | 手工触发 |

`adapters/` 目录里已经备好三个指针文件，复制到项目根即可。

## 五、和 easyeda-api 技能的分工

| | `easyeda-api` | `wise-eda`（本技能） |
|---|---|---|
| 管什么 | **怎么操作** EDA（API 调用、对象属性） | **怎么设计**（流程、规则、判断、验证） |
| 输出 | 代码/工具调用 | 决策 + 文件 + 检查报告 |
| 关系 | 执行层 | 决策层 |

正确用法：本技能决定"要放什么、放哪、多大"，`easyeda-api` 负责"怎么把它放进软件里"。
两个都装，效果最好；只装本技能，走通道 C/D 也能干活。

## 六、探测不到工具时的降级顺序

```
有 eda-api 桥接？ ──是──> 通道 A
   │否
有 MCP？ ──是──> 通道 B
   │否
用户能操作 EDA？ ──是──> 通道 C（指令单 + 截图验收）
   │否
──> 通道 D（只出文件，用户自己录）
```

**禁止**：为了"显得能干"而假装接口存在，或编造工具返回值。
