# 智能仓储 WMS · Python 多 Agent 服务

FastAPI + LangChain + LangGraph 实现的「1 位调度主管 + 4 位专家」多 Agent 服务，端口 `8000`，
严格对接 `docs/04-接口契约.md` 第 0/1/10/12 章。

---

## 1. 目录结构

```
fastapi/
├── requirements.txt
├── .env / .env.example        # 配置（LLM / DB / 编排参数）
├── README.md
├── run.py                     # uvicorn 启动入口（:8000）
└── app/
    ├── main.py                # FastAPI 实例、CORS、路由挂载、/health
    ├── core/
    │   ├── config.py          # pydantic-settings 读 .env，并强制 NO_PROXY 直连
    │   ├── db.py              # SQLAlchemy Core + text() 原生 SQL、JSON 序列化、q_page
    │   └── llm.py             # ChatOpenAI 工厂（x-opencode-session / trust_env=False）
    ├── models/schemas.py      # Pydantic 请求/响应模型
    ├── agent/
    │   ├── registry.py        # 团队编制：5 个 agent 元数据 + 工具清单（与契约 10.3 一致）
    │   ├── prompts.py         # 中文系统提示词（主管 / 4 专家 / 最终回答）
    │   ├── tools_stock.py     # 库存查询专家工具（3 个）
    │   ├── tools_order.py     # 单据管理专家工具（3 查询 + 2 建单）
    │   ├── tools_alert.py     # 预警分析专家工具（4 个）
    │   ├── tools_stats.py     # 统计分析专家工具（3 个）
    │   ├── workers.py         # 子 Agent：LLM.bind_tools + 多轮工具循环 + 步骤时间线
    │   └── supervisor.py      # 调度主管：专家即工具，LangGraph StateGraph 编排 + 流式回答
    └── routers/
        ├── sessions.py        # 会话/消息/步骤 CRUD（含 chat 复用的落库助手）
        └── chat.py            # POST /api/agent/chat（SSE）
```

---

## 2. 安装与启动

```powershell
cd fastapi
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.org/simple
.venv\Scripts\python.exe run.py
# → http://127.0.0.1:8000/health
```

> 本机 `UV_DEFAULT_INDEX` 指向清华源会 403，装包必须显式 `-i https://pypi.org/simple`。
> `run.py` 会设置 `NO_PROXY`，`core/llm.py` 用 `httpx.Client(trust_env=False)`，两者共同保证
> 直连 `https://opencode.ai/...`，不受本机 Clash(7897) 系统代理影响。

`.env` 关键项（默认值已可跑通）：

```ini
DB_URL=mysql+pymysql://root:060615@127.0.0.1:3306/wms?charset=utf8mb4
LLM_BASE_URL=https://opencode.ai/inference/go/openai/v1
LLM_API_KEY=oc_sk_...
LLM_MODEL=deepseek-v4.1-flash
LLM_SESSION=wms-agent          # 网关必带请求头 x-opencode-session，任意非空值
MAX_EXPERT_ROUNDS=2            # 配置 2 → 1 轮真实分派 + 1 轮直接收尾（不调 LLM）
MAX_TOOL_ROUNDS=2              # 单个专家最多 2 轮工具调用
CORS_ORIGINS=*
```

时延控制（默认值）：`PLANNER_MAX_TOKENS=200`、`WORKER_MAX_TOKENS=450`（temperature 0.1）、
`ANSWER_MAX_TOKENS=600`、专家摘要每人裁剪 800 字/合计 2400 字后喂给回答模型。

---

## 3. 接口清单

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | `{"status":"ok","model":"deepseek-v4.1-flash","db":"ok"}` |
| GET | `/api/agent/team` | 团队编制（前端侧栏） |
| GET | `/api/agent/sessions?userId=1` | 会话列表，`update_time` 倒序（数组） |
| POST | `/api/agent/sessions` | `{userId,username,title?}` → `{sessionId,title}` |
| DELETE | `/api/agent/sessions/{sessionId}?userId=1` | 逻辑归档（`ai_session.status=0`） |
| GET | `/api/agent/sessions/{sessionId}/messages` | 历史消息（assistant 带 `agentsUsed/toolCalls/durationMs`） |
| GET | `/api/agent/sessions/{sessionId}/steps?messageId=13` | 执行步骤回放 |
| POST | `/api/agent/chat` | SSE 对话 |

### 3.1 SSE 帧（5 种事件）

```
event: start
data: {"sessionId":"...","userMessageId":1,"assistantMessageId":2,"runId":1,"title":"..."}

event: step
data: {"stepNo":1,"stepType":"delegate","agentName":"stock_agent","agentLabel":"库存查询专家","toolName":null,"status":"running","title":"调度主管 → 库存查询专家","input":null,"summary":null,"durationMs":0}

event: delta
data: {"text":"增量"}

event: done
data: {"messageId":2,"answer":"完整答案","agentsUsed":2,"toolCalls":8,"durationMs":75665}

event: error
data: {"message":"中文原因"}
```

- `stepType ∈ {plan, delegate, tool_start, tool_end, summary, answer}`，`status ∈ {running, success, error}`。
- 同一逻辑步骤的 `running` / `success` 共用一个 `stepNo`，前端按 `stepNo` 原地更新；
  落库采用**原地更新**（`ai_execution_step` 一行），`GET /steps` 直接还原最终时间线。
- 帧之间以 `\n\n` 分隔，`data` 为单行 JSON（`ensure_ascii=False`）。
- 客户端断开：停止写入，assistant 消息 `status=2`，`ai_run.status='cancelled'`。

---

## 4. 数据库边界

- **只读**：`wms_stock / wms_stock_flow / wms_goods / wms_warehouse / wms_area / wms_location /
  wms_supplier / wms_customer / wms_category / wms_inbound_order(+detail) / wms_outbound_order(+detail) /
  wms_transfer_order / wms_stock_adjust / wms_check_order / wms_freeze_order`
- **读写**：`ai_session / ai_message / ai_execution_step / ai_run`
- **唯一业务写入**：`wms_inbound_order(+detail)`、`wms_outbound_order(+detail)`，固定
  `status=0`、`source='ai'`。**全服务不存在任何 UPDATE / DELETE `wms_stock` 的语句。**
- 单号与 Java 一致：`RK` / `CK` + `yyyyMMdd` + 4 位当日流水（如 `RK202611190001`）。
- 出库草稿创建前，按 `(location_id, goods_id, batch_no)` 聚合后逐组校验
  `available = quantity - frozen_qty`，任一组不足则整单拒绝（事务回滚），
  返回 `库位[A-01-01] 商品[65W 氮化镓充电器] 可用 300 不足 400，已拒绝整单创建`。

---

## 5. 编排逻辑

1. `ai_message` 全量历史（最近 10 条、仅 `user/assistant`）→ LangChain 消息。
2. 主管 LLM 绑定 4 个「专家工具」（参数只有一个 `task`），`LangGraph StateGraph`：
   `supervisor → experts → supervisor`，最多 `MAX_EXPERT_ROUNDS=2`（实际只做 1 轮真实分派）。
3. **同一轮多个专家并行执行**：`asyncio.gather(..., return_exceptions=True)`，单个专家异常不拖垮整轮，
   失败专家以 `status=error` + 中文原因回灌主管；`stepNo` 由 `itertools.count` 发号（并发不重号），
   时间线允许交错（前端按 `stepNo` upsert）。
4. 同一位专家本轮被重复派发时**直接复用缓存结论**，不再重跑。
5. 专家内部 `bind_tools` 多轮循环（≤2），工具调用与步骤落库都放 `asyncio.to_thread`，不阻塞事件循环。
6. 主管拿到结论后，发 `summary`（统计）→ `answer`（running），再做一次**不带 tools 的流式调用**
   逐块发 `delta`，结束后 `answer/success`，最后 `done`。
7. 工具统一返回**紧凑 JSON 字符串**（`truncated=true` 表示按 `items` 裁剪过），
   避免把整库数据塞进上下文。

---

## 6. 自检结果（真实 LLM 调用）

```text
$ curl -s http://127.0.0.1:8000/health
{"status":"ok","model":"deepseek-v4.1-flash","db":"ok"}
```

时延（并行专家 + token 限长后，同一问题各跑多次）：

| 用例 | 首帧 step | 首字 TTFB | 总时延 | 专家 / 工具调用 |
|---|---|---|---|---|
| 单专家「65W 充电器还有多少？」 | 0.65s | 18.1s | **20.4s** | 1 / 2 |
| 双专家「中央仓的充电器还够不够？不够的给个补货建议」 | 0.53~0.68s | 20.9~23.6s | **23.5 / 24.4 / 26.7s** | 2 / 3~5 |

`GET /api/agent/sessions/{sid}/steps?messageId=…` 可回放完整时间线；并行专家的 `delegate` 步骤
开始时间相同、`stepNo` 不重复（10 行 / 10 个不同 stepNo 已验证）。

---

## 7. 排错

| 现象 | 原因 / 处理 |
|---|---|
| `400 MissingSessionID` | 少了 `x-opencode-session` 请求头（`llm.py` 已默认注入） |
| 请求挂住 / 120s 超时 | 走了系统代理，检查 `NO_PROXY` 与 `trust_env=False` |
| `pip install` 403 | 加 `-i https://pypi.org/simple` |
| 首字延迟 6-20s | 专家分派需要多轮 LLM 调用，属于正常时延 |
