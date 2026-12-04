# 05 · 仓储多 Agent 设计

> 服务：`fastapi/`（FastAPI 0.115+ / LangChain 1.x / LangGraph）
> 端口：`8000` · 入口：`POST /api/agent/chat`（SSE）
> 模型：`deepseek-v4.1-flash`（OpenAI 兼容协议 · opencode go 网关）

---

## 1. 设计目标

| 目标 | 反目标（明确不做） |
|---|---|
| 用一句中文完成"查数 + 分析 + 建议" | 不做通用聊天机器人 |
| 每个数字都能追溯到真实库表 | 不让模型自由发挥编数据 |
| 用户看得见每一步在干什么 | 不做黑盒"思考中…" |
| 能动手但不越权 | 不直接改库存、不代审单据 |
| 服务重启上下文不丢 | 不依赖内存会话 |

---

## 2. 为什么是"1 + 4"子智能体模式

### 2.1 单 Agent 的失败模式

把库存、单据、预警、统计塞进一个提示词 + 20 个工具，会立刻遇到：

- **工具选择错**：`query_stock` 与 `query_low_stock` 语义重叠，模型经常选错。
- **上下文污染**：查单据返回 200 行明细后，模型忘了原始问题。
- **无法并行**：复合问题只能串行思考。
- **难演进**：加一个能力就要重写主提示词。

### 2.2 子智能体模式（LangChain 官方模式）

**主管把专家当工具**：

```python
# 主管的工具（伪代码）
@tool
def ask_stock_agent(task: str) -> str:
    """把库存类子任务交给库存查询专家。"""
    return run_worker(STOCK_AGENT, task)
```

- 专家各自持有 **3~5 个专属工具**，工具集合小且语义清晰 → 选择准确率高。
- 专家内部完成"调工具 → 读结果 → 小结"，**只把结论回给主管** → 上下文天然压缩。
- 新增能力 = 新增一个专家 + 在主管侧注册一个工具，主提示词不动。
- 复合问题天然支持：主管依次调两位专家，最后汇总。

---

## 3. 团队编制

| key | 中文名 | 职责 | 工具 |
|---|---|---|---|
| `main_agent` | 调度主管 | 理解意图、拆解任务、决定调谁、整合答案 | 4 个专家工具 |
| `stock_agent` | 库存查询专家 | 实时库存、库存流水、仓库库位结构 | `query_stock` `query_stock_flow` `query_location_structure` |
| `order_agent` | 单据管理专家 | 六类单据查询 + 代建出入库草稿 | `query_inbound_orders` `query_outbound_orders` `query_other_orders` `create_inbound_draft` `create_outbound_draft` |
| `alert_agent` | 预警分析专家 | 低库存/超储/临期 + 补货建议 | `query_low_stock` `query_over_stock` `query_expiring_stock` `suggest_replenishment` |
| `stats_agent` | 统计分析专家 | 出入库趋势、库存结构、单据状态分布 | `query_io_trend` `query_stock_structure` `query_order_status_dist` |

### 3.1 主管提示词要点

```
你是智能仓储 WMS 的调度主管。你有 4 位专家可以调用。
1. 先判断问题需要哪几位专家：库存数值类→库存专家；单据明细/建单→单据专家；
   预警/补货→预警专家；趋势/占比/分布→统计专家。复合问题按顺序多次调用。
2. 把子任务写成**自包含**的一句话（专家看不到用户原话）：
   ✅ "查询中央仓商品'充电器'相关商品的在库量、冻结量、可用量"
   ❌ "查一下那个"
3. 不要编造任何数字。专家没给你的数据，回答里就说没有。
4. 最终答案用 Markdown：结论先行 → 表格列数据 → 建议。金额/数量带单位。
5. 涉及写操作时只创建草稿，并明确提示"已生成草稿，请在单据管理审核"。
```

### 3.2 专家提示词要点

```
你是<角色>。只处理与<领域>相关的问题，用手中的工具查真实数据库。
1. 先想清楚要查什么，再调用工具；一次只调一个，拿到结果再决定下一步。
2. 工具返回 JSON；数据为空就如实说"未查询到"，不要猜。
3. 用 3~8 行中文小结结论，直接给数字，不要寒暄。
4. 你不负责写库（单据专家除外，且只能写草稿）。
```

---

## 4. 编排流程

```
                     ┌──────────────────────────────┐
用户提问 ──► 落库 ──►│ ① 取会话历史（多轮记忆）        │
                     └──────────────┬───────────────┘
                                    ▼
                     ┌──────────────────────────────┐
                     │ ② 主管 planning（bind 4 工具）│
                     └──────────────┬───────────────┘
                       有 tool_calls │ 无 tool_calls
                    ┌───────────────┴────────────┐
                    ▼                            │
      ┌──────────────────────────┐               │
      │ ③ 逐个执行专家            │               │
      │   emit delegate(running)  │               │
      │   worker: 工具循环         │               │
      │     emit tool_start       │               │
      │     emit tool_end(+耗时)  │               │
      │   emit delegate(success)  │               │
      └──────────┬───────────────┘               │
                 │ 结果作为 tool 消息回灌主管      │
                 └──────────► 最多 3 轮 ◄─────────┘
                                    ▼
                     ┌──────────────────────────────┐
                     │ ④ 最终汇总（不带 tools，流式） │──► delta × N
                     └──────────────┬───────────────┘
                                    ▼
                                  done
```

### 4.1 为什么最后单独做一次流式调用

主管的 planning 调用是**非流式**的（要拿完整的 `tool_calls`）。如果直接把 planning 的最终文本当答案，就没有打字机效果。
因此第 ④ 步用一个**不带 tools 的流式调用**，把"用户问题 + 专家结论"重新组织成面向用户的 Markdown，边生成边推送。
好处：流式稳定、格式可控、工具调用与展示解耦。

### 4.2 轮次与预算

| 限制 | 值 | 理由 |
|---|---|---|
| 主管最大轮次 | 3 | 足够覆盖"库存+预警+建单"复合任务，防止死循环 |
| 单专家最大工具轮次 | 4 | 专家内部通常是 1~2 次 |
| 单工具结果 | ≤ 50 行，超出截断并标 `truncated` | 保护上下文 |
| LLM 超时 | 60s | 网关首字节 1.5~2.7s，留足余量 |
| 单轮总预算 | ≈ 25s（2 专家） | 与产品目标一致 |

---

## 5. 执行步骤协议（时间线）

### 5.1 步骤模型

| `step_type` | 谁发 | 含义 | 是否落库 |
|---|---|---|---|
| `plan` | 主管 | 判断意图、决定分派 | ✅ |
| `delegate` | 主管 | 分派某专家（running → success） | ✅ |
| `tool_start` | 专家 | 开始调某个数据工具 | ✅ |
| `tool_end` | 专家 | 工具返回（带 `summary` 与 `duration_ms`） | ✅ |
| `summary` | 主管 | 汇总阶段 | ✅ |
| `answer` | 主管 | 开始输出正文 | ✅ |

### 5.2 一次真实对话的步骤序列

问题：**「中央仓的充电器还够不够？不够的给个补货建议。」**

| stepNo | stepType | agent | tool | title | 结果摘要 |
|---|---|---|---|---|---|
| 1 | plan | main_agent | — | 识别为库存 + 预警复合问题 | 分派库存、预警两位专家 |
| 2 | delegate | stock_agent | — | 调度主管 → 库存查询专家 | running → success 0.8s |
| 3 | tool_start | stock_agent | query_stock | 查询实时库存 | — |
| 4 | tool_end | stock_agent | query_stock | 查询实时库存 | 充电器类 3 个 SKU，可用 480/90/1450 |
| 5 | delegate | alert_agent | — | 调度主管 → 预警分析专家 | running → success 1.1s |
| 6 | tool_start | alert_agent | query_low_stock | 查询低库存 | — |
| 7 | tool_end | alert_agent | query_low_stock | 查询低库存 | 22.5W 快充头缺口 60，建议补 510 |
| 8 | tool_start | alert_agent | suggest_replenishment | 生成补货建议 | — |
| 9 | tool_end | alert_agent | suggest_replenishment | 生成补货建议 | 建议向绿联科技补 510 件 |
| 10 | summary | main_agent | — | 汇总专家结论 | — |
| 11 | answer | main_agent | — | 输出结论 | 流式 delta |

前端折叠后显示：**「已协同 2 位专家 · 5 次工具调用 · 12.3s」**

---

## 6. 记忆设计

```
ai_session ──┬── ai_message(user)      ← 用户提问
             ├── ai_message(assistant) ← 最终答案 + 统计
             ├── ai_execution_step × N ← 时间线
             └── ai_run                ← 单轮指标
```

| 问题 | 方案 |
|---|---|
| 多轮上下文怎么拼 | 取该会话**全部** `ai_message`（按 id 升序），`role` 映射为 `user/assistant` |
| 会话太长怎么办 | 本期不做摘要，靠工具结果截断 + 专家结论压缩；超长会话建议新建 |
| 服务重启会丢吗 | 不会，全在 MySQL；重启后按 `session_id` 续聊 |
| 历史步骤怎么回放 | `GET /api/agent/sessions/{sid}/steps?messageId=` 按 `step_no` 升序返回 |

---

## 7. 写操作安全设计

### 7.1 唯一可写：草稿单

```
create_inbound_draft(goods_id, location_id, quantity, price, supplier_id?, remark?)
  → INSERT wms_inbound_order (status=0, source='ai', order_no=RK+日期+流水)
  → INSERT wms_inbound_detail × N
  → 返回 {"orderNo":"RK202411190007","status":"草稿"}

create_outbound_draft(...)
  → ① 逐行查 wms_stock 的 (quantity - frozen_qty)
  → ② 任一行不足 → 整体回滚 + 返回 {"error":"库位[A-01-01] 商品[..] 可用 260 不足 300"}
  → ③ 全部满足 → INSERT wms_outbound_order(status=0, source='ai') + detail
```

### 7.2 三层防线

| 层 | 措施 |
|---|---|
| 代码层 | Python 侧工具**只**执行 `INSERT` 到 `wms_*_order/detail`，代码里没有 `UPDATE wms_stock` |
| 数据层 | 单据 `status=0` 是"未生效"状态，库存只在审核时被 Java 侧改动 |
| 流程层 | 人必须在入库/出库列表点「审核」，且审核走 Java 的服务层校验 |

### 7.3 为什么不用"AI 直接调 Java 接口建单"

- 需要给 AI 服务发一个服务账号 Token，等于开了一个可以调所有业务接口的后门。
- 直接插草稿单的影响面被限制在两张表，且状态不可跳过审核。

---

## 8. LLM 接入细节

### 8.1 配置

```env
LLM_BASE_URL=https://opencode.ai/inference/go/openai/v1
LLM_API_KEY=oc_sk_xxx
LLM_MODEL=deepseek-v4.1-flash
LLM_TIMEOUT=60
LLM_SESSION_HEADER=wms-agent
```

### 8.2 必踩的坑

`POST /chat/completions` **必须**带 `x-opencode-session` 头，否则 400 `MissingSessionID`：

```python
ChatOpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.llm_api_key,
    model=settings.llm_model,
    default_headers={"x-opencode-session": settings.llm_session_header},
    temperature=0.2,
    timeout=60,
)
```

### 8.3 网络

- **直连**网关（`1.5~2.7s` 首字节），**不要走本机 7897 代理**（会偶发 120s 挂死）。
- 进程内设置 `NO_PROXY` 含 `opencode.ai`，避免 `httpx` 读取系统代理。

### 8.4 换供应商

只改 `.env` 三个值（`base_url` / `api_key` / `model`），代码零改动——因为全部走 OpenAI 兼容协议。

---

## 9. SSE 协议规范

### 9.1 帧格式

每个事件三行 + 空行：

```
event: step
data: {"stepNo":2,"stepType":"delegate",...}

```

### 9.2 事件定义

| event | 触发 | 关键字段 | 前端行为 |
|---|---|---|---|
| `start` | 请求受理 | `sessionId` `userMessageId` `assistantMessageId` `runId` `title` | 定位会话、插入占位气泡 |
| `step` | 任一步骤变化 | `stepNo` `stepType` `agentName` `agentLabel` `toolName` `status` `title` `input` `summary` `durationMs` | 按 `stepNo` upsert 时间线行 |
| `delta` | 正文增量 | `text` | 追加到气泡（Markdown 实时渲染） |
| `done` | 正常结束 | `messageId` `answer` `agentsUsed` `toolCalls` `durationMs` | 收尾、折叠时间线、刷新会话列表 |
| `error` | 异常 | `message` | 显示错误气泡 |

### 9.3 实现约束

- `data` 必须是**单行 JSON**（`ensure_ascii=False`），否则前端按行解析会断。
- 每个 `step` 必须先落库再发送：即使客户端断开，历史回放仍然完整。
- 生成器每帧前 `await request.is_disconnected()`，断开则停止。
- 不允许在 SSE 中抛未捕获异常（会截断流且前端拿不到 `error`），全程 `try/except` 包住。

---

## 10. 工具设计规范

### 10.1 签名与文档

```python
@tool
def query_stock(keyword: str = "", warehouse: str = "", limit: int = 20) -> str:
    """查询实时库存。

    Args:
        keyword: 商品名称或编码关键字，可为空。
        warehouse: 仓库名称或编码关键字，可为空表示全部仓库。
        limit: 返回条数上限，默认 20，最大 50。
    """
```

- **docstring 用中文**：模型据此决定何时调用、参数怎么填。
- 必填参数尽量少；关键字查询优先（用户说"充电器"，不要强求传 goods_id）。

### 10.2 返回格式

```json
{
  "count": 3,
  "rows": [
    {"goodsCode":"G10001","goodsName":"65W 氮化镓充电器","warehouse":"中央仓",
     "location":"A-01-01","batchNo":"B240901","quantity":500,"frozenQty":20,"availableQty":480}
  ],
  "truncated": false
}
```

- 统一 `{count, rows, truncated}`，字段名与 Java 接口一致（camelCase）。
- 空结果返回 `{"count":0,"rows":[],"note":"未查询到匹配数据"}`，**不要**返回空字符串。
- 超过 `limit` 或 50 行时截断并置 `truncated: true`，提示模型"结果被截断，可缩小范围再查"。

### 10.3 15 个工具一览

| 专家 | 工具 | 数据来源 | 关键参数 |
|---|---|---|---|
| 库存 | `query_stock` | `wms_stock`+`goods`+`warehouse`+`location` | keyword / warehouse / limit |
| 库存 | `query_stock_flow` | `wms_stock_flow` | goodsKeyword / bizType / days |
| 库存 | `query_location_structure` | `warehouse`+`area`+`location` | warehouse |
| 单据 | `query_inbound_orders` | `wms_inbound_order`(+detail) | status / orderNo / days |
| 单据 | `query_outbound_orders` | `wms_outbound_order` | status / orderNo / days |
| 单据 | `query_other_orders` | transfer/adjust/check/freeze | type / status |
| 单据 | `create_inbound_draft` | 写 order+detail | items[] / supplier / remark |
| 单据 | `create_outbound_draft` | 写 order+detail（先校验可用量） | items[] / customer / remark |
| 预警 | `query_low_stock` | goods LEFT JOIN stock | warehouse |
| 预警 | `query_over_stock` | goods LEFT JOIN stock | warehouse |
| 预警 | `query_expiring_stock` | stock+goods+location | days |
| 预警 | `suggest_replenishment` | low_stock + goods 安全线 | warehouse |
| 统计 | `query_io_trend` | `wms_stock_flow` | days |
| 统计 | `query_stock_structure` | stock+goods+category | dimension(category/warehouse) |
| 统计 | `query_order_status_dist` | 各单据表 | type |

---

## 11. 失败模式与降级

| 场景 | 表现 | 处理 |
|---|---|---|
| LLM 超时 | 无 `delta` | 捕获后发 `error`「模型响应超时，请重试」，`ai_run.status='error'` |
| 工具 SQL 报错 | 专家拿不到数据 | 工具内 catch → 返回 `{"error":"查询失败: ..."}`，让模型如实告知 |
| 模型空回答 | `answer` 为空 | 兜底文案「本次未获得有效结果，请换个说法再问」 |
| 客户端断开 | 流中断 | 停止写入，保留已产出内容，`status=2` |
| 网关 400（缺 session 头） | 全部失败 | 启动自检：`/health` 里做一次轻量 ping，配置错立刻暴露 |
| 出库草稿库存不足 | 建单失败 | 整单回滚，把「库位/商品/可用/申请」原样告诉用户 |

---

## 12. 二期增强（6 专家 + 3 技能 + MCP + 引用跳转）

一期是"4 位专家把数查出来给人看"。二期解决三件事：**能力覆盖不全**、**结论落地成本高**、**只能在这个页面用**。

### 12.1 专家扩到 6 位：补上"作业现场"和"货品质量"两个视角

| 新增专家 | 为什么必须单独成军 | 工具 |
|---|---|---|
| `ops_agent` 库位与作业专家 | "A 区放得下吗""这批货该放哪"是**空间问题**，库存专家只看数量不看容量 | `query_location_utilization`（占用率）、`query_location_occupancy`（分布）、`suggest_putaway`（上架建议） |
| `quality_agent` 效期与质检专家 | "临期怎么处理""这批为什么被冻"是**处置问题**，预警专家只报风险不给方案 | `query_freeze_orders`、`query_expiry_risk`（分层）、`suggest_disposal`（促销/调拨/退货/报损）、`query_batch_trace`（批次全链路追溯） |

**为什么不是继续往 4 位专家塞工具**：单专家工具超过 6 个后选择准确率明显下降，且上下文互相污染。按"问题域"而非"数据表"切分，是子智能体模式的收益来源。

### 12.2 技能层（skill）：把"多步操作"沉淀成一次调用

专家解决"取数"，但用户要的是**成品**。三个技能都是**纯编排**（内部并行调底层工具、不调 LLM），因此快且结果稳定：

| 技能 | 用户怎么说 | 内部动作 |
|---|---|---|
| `skill_stock_health_report` | 「库存健康状况怎么样，给我个体检报告」 | 库存汇总 ∥ 低库存 ∥ 超储 ∥ 临期 ∥ 7 天趋势 → 汇总成分级结论 |
| `skill_replenishment_plan` | 「该怎么补货」 | 低库存明细 ∥ 供应商 ∥ 建议补货量 → 补货清单（含是否已建草稿） |
| `skill_order_pipeline_review` | 「单据有没有积压」 | 六类单据 × 四状态统计 → 超时未审清单 |

设计取舍：**技能不调 LLM**。企业级实践里，"固定步骤的确定性任务"交给代码编排比交给模型规划更稳、更快、更省钱；模型只负责"决定调哪个技能"。

### 12.3 引用跳转（references）：让结论能点

一期回答完就结束了，用户还得自己去菜单里找那张单。二期让 AI 的回答**携带结构化引用**：

```
AI: "G10002 缺口 60，建议补 510"
     [65W 氮化镓充电器] [G10002 库存] [低库存预警]   ← 点击直接跳到已筛选的页面
```

- 引用由**工具返回里的结构化提示**推导，不让模型自由编造路径
- 路径白名单 + query 键白名单（见契约 10.2），杜绝"跳转到不存在的页面"
- 持久化到 `ai_message.references_json`，历史会话回放同样可点
- 跳转后目标页把 query 预填进筛选条件，**用户一眼看到"AI 说的就是这一行"**

### 12.4 浮动助手：从"一个页面"到"随时可用"

一期必须离开当前页面去 `/agent/chat`；二期做成右下角浮窗：

| 能力 | 实现 |
|---|---|
| 唤起 | 右下角悬浮球，全局挂载（`/login`、`/agent/chat`、`/404` 隐藏） |
| 尺寸 | 三档（360×460 / 420×600 / 560×760）+ 拖拽 resize |
| 位置 | 拖标题栏移动，位置记入 `localStorage` |
| 关闭 | 最小化回球、`Esc`、点击引用后自动收起（避免挡目标页） |
| 复用 | `useAgentChat` composable + `AgentMessage`/`AgentStepTimeline`/`ReferenceChips` 组件，与整页聊天页共用同一套逻辑 |

**为什么要抽 composable**：SSE 解析、stepNo 原地更新、中断控制这套逻辑一旦复制两份，必然出现"聊天页修好了浮窗没修"的漂移。

### 12.5 MCP：把仓储能力开放给外部 Agent

`app/mcp_server.py` 用官方 `mcp` 包起一个 stdio server，暴露 4 个工具给 Claude Desktop / Cursor 等客户端：

```
wms_query_stock · wms_query_low_stock · wms_query_inbound_orders · wms_create_inbound_draft
```

意义不是"多一个入口"，而是**能力复用**：同一套只读 SQL 与草稿写入逻辑，既服务于本系统前端，也能被外部 IDE 里的 Agent 直接调用，而不必再写一遍。

### 12.6 二期验收

| 项 | 期望 |
|---|---|
| 团队规模 | `GET /api/agent/team` 返回 6 专家 + 3 技能，工具数 ≥ 24 |
| 报告类问题 | 「库存体检报告」命中 skill，输出分级结论 |
| 质量类问题 | 「哪些货快过期、怎么处理」命中 `quality_agent`，给出处置方案 |
| 空间类问题 | 「A 区库位够不够用」命中 `ops_agent`，给出占用率 |
| 引用 | 每个回答带 1~8 个可点引用；点击后目标页筛选条件正确 |
| 浮窗 | 任意业务页可唤起，拖动/三档缩放/最小化/Esc 正常 |
| MCP | `python -m app.mcp_server` 可被客户端列出 4 个工具 |
| 时延 | 双专家不劣于一期 23–27s |

---

## 13. 评测建议

| 用例 | 期望 |
|---|---|
| 「65W 充电器还有多少」 | 单专家 + 1~2 次工具 |
| 「中央仓的充电器还够不够？不够给补货建议」 | ≥2 专家（库存 + 预警），含表格 |
| 「最近 7 天出入库趋势」 | 统计专家，输出趋势数字 |
| 「哪些货快过期了」 | 预警专家，临期列表 + 剩余天数 |
| 「帮我建一张 100 个 65W 充电器的入库草稿」 | 单据专家，返回 `RK` 单号，状态草稿 |
| 「帮我出库 99999 个充电器」 | 单据专家拒绝，说明可用不足 |
| 追问「那华东仓呢」 | 命中多轮记忆，不再重复问背景 |
| 无关问题「今天天气怎么样」 | 说明只处理仓储问题，不编造 |
