# AGENT.md

> **给所有 AI 编码助手（Claude / Codex / Cursor / Copilot / DSH）的项目宪法。**
> 动手前先读完第 0、1、3 节。第 3 节是铁律，违反即回滚。

本文件是**唯一权威**。当它与 `README.md`、`fastapi/README.md`、任何 docs 冲突时，以本文件 + 实际代码为准（已知冲突见第 8 节）。

---

## 0. 30 秒速览

**智能仓储 WMS**：Java 业务后台 + Python 多 Agent 服务 + Vue 前端。三端独立进程，前端用 Vite 代理分流。

| 端 | 技术栈 | 端口 | 一句话职责 | 入口 |
|---|---|---|---|---|
| `springboot/` | Java 21 · Spring Boot 3.5.9 · MyBatis-Plus 3.5.12 · MySQL | **8080** | 业务唯一真源：库存、单据、主数据、登录鉴权 | `springboot/src/main/java/.../WmsApplication.java` |
| `fastapi/` | Python 3.13 · FastAPI · LangChain · LangGraph | **8000** | AI 层：多 Agent 编排、工具、RAG、SSE | `fastapi/run.py` → `app/main.py` |
| `vue/` | Vue 3.5 · Element Plus · Tailwind 4 · Vite 7 | **5173** | 统一界面（含 AI 悬浮助手 + 全屏对话页） | `vue/src/main.js` |

**数据流一句话**：Vue → `/api/agent/*` 走 8000（AI），其余 `/api/*` 走 8080（业务）；Agent 只经 SQLAlchemy 读 MySQL，**永不写库存、永不调 Java 接口**。

**AI 层拓扑**：`1 调度主管（manager）+ 8 专家（worker）+ 3 技能（skill）`，见 `fastapi/app/agent/registry.py:13` 的 `TEAM`。

---

## 1. 快速开始

### 1.1 环境前置（本机已具备，换机照抄）

| 依赖 | 版本 | 本机路径 |
|---|---|---|
| Python | 3.13.x | PATH |
| JDK | 21+（本机 25 可跑，编译目标 21） | `C:\Program Files\Java\jdk-25.0.4` |
| Maven | 3.9.x | PATH（`mvn`） |
| Node | 24.x | `D:\node.exe` |
| MySQL | 9.3（8.0+ 亦可） | 端口 3306，`root` / `060615` |

### 1.2 建库（**顺序不可乱**）

```powershell
cd "C:\Users\28321\Desktop\小白也要变大神\LearningAI\智能仓储WMS"

# ① 基础业务库 + 演示数据（会重建 wms 库）
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init-db.ps1

# ② 三期：RAG 知识库 + AI 设置（幂等）
mysql -uroot -p060615 --default-character-set=utf8mb4 -e "source sql/05-ai-settings.sql"

# ③ 四期 L1/L2-a：知识库正文 + Agent 动态注册（ALTER 会报 1060，必须带 --force）
mysql -uroot -p060615 --default-character-set=utf8mb4 --force -e "source sql/06-kb-agent-config.sql"

# ④ 四期 L2-b：HTTP 外部工具
mysql -uroot -p060615 --default-character-set=utf8mb4 -e "source sql/07-http-tool.sql"
```

> 只跑 ① 也能启动：`main.py` 的 lifespan 对 ②③④ 缺失做了 try/except，只会打 warning，不会崩。

### 1.3 装依赖

```powershell
cd fastapi
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.org/simple
```

> 本机 `UV_DEFAULT_INDEX` 指向清华源会 **403**，必须显式 `-i https://pypi.org/simple`。

### 1.4 启动 / 停止

```powershell
# 三端一键起（各开独立窗口）
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-all.ps1

# 单端
cd fastapi;  .venv\Scripts\python.exe run.py          # → 8000
cd vue;      npm run dev                               # → 5173
cd springboot; mvn -B -DskipTests spring-boot:run      # → 8080

# 看谁占了端口（不加 -Kill 只列出，不动手）
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-all.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop-all.ps1 -Kill
```

### 1.5 健康检查（改完必跑）

```powershell
curl.exe -s http://127.0.0.1:8000/health
# {"status":"ok","model":"deepseek-v4.1-flash","llmConfig":"...","ragEnabled":"1","db":"ok"}
curl.exe -s http://127.0.0.1:8000/api/agent/team
```

`/health` 字段含义：`db=error` → MySQL 连不上或没建库；`status=degraded` → 只有 db 挂；`model` 来自运行期配置（不是 `.env`）。

---

## 2. 目录地图：「改 X 看 Y」

### 2.1 AI 层（`fastapi/app/agent/`）—— 最常动的地方

| 文件 | 职责 | 动它的典型场景 |
|---|---|---|
| `registry.py` | **团队编制唯一真源**：`TEAM`（12 条目）+ 每个 agent 的工具清单 | 加/删工具、加/删专家、改标签 |
| `prompts.py` | 中文系统提示词：主管派活 / 8 专家 / 最终回答 | 改语气、改路由倾向、改输出格式 |
| `supervisor.py` | 主管：`_make_expert_tools()` 专家即工具、`_build_graph()` LangGraph、`_stream_answer()` 流式出口 | 改编排拓扑、改轮次、改时延 |
| `workers.py` | 工人内循环：`bind_tools` + 多轮工具 + 步骤时间线 + 摘要 | 改内循环策略、改工人温度/max_tokens |
| `skills.py` | 3 个技能：`asyncio.gather` 并行调裸工具，**不调 LLM** | 改确定性报表 |
| `tools_stock.py` / `tools_order.py` / `tools_alert.py` / `tools_stats.py` / `tools_ops.py` / `tools_quality.py` / `tools_master.py` / `tools_kb.py` | **30 个 `@tool`**，各自只碰自己领域的表 | 加查询、改建单校验 |
| `references.py` | 回答里的可点引用：`ALLOWED_PATHS` 白名单 + `MAX_ITEMS=8` | 加引用路径 |
| `dynamic.py` | L2-a：管理员在页面注册的**自定义 Agent**（存 `sys_agent_config`） | 改动态编制 |
| `http_tool.py` | L2-b：外部 HTTP 接口包装成工具（`impl_type='http'`） | 改外部工具调用/鉴权/SSRF 白名单 |
| `tool_registry.py` | 工具名 → 可调用对象的运行期登记 | 新增工具后注册 |
| `mcp_server.py` | MCP Server，把工具暴露给外部 MCP 客户端 | 改 MCP 暴露面 |

### 2.2 AI 层其余

| 路径 | 职责 |
|---|---|
| `fastapi/app/routers/chat.py` | `POST /api/agent/chat`（SSE），`router` 前缀 `/api/agent`（`chat.py:20`） |
| `fastapi/app/routers/sessions.py` | 会话/消息/步骤 CRUD（`sessions.py:17`） |
| `fastapi/app/routers/kb.py` | `/api/agent/kb` 知识库管理（`kb.py:33`） |
| `fastapi/app/routers/agents_admin.py` | `/api/agent/agents` 自定义 Agent 管理（`agents_admin.py:26`） |
| `fastapi/app/routers/http_admin.py` | `/api/agent/http-tools` 外部工具管理（`http_admin.py:26`） |
| `fastapi/app/core/config.py` | pydantic-settings 读 `.env`；`_enforce_direct_connection()` 强制 NO_PROXY 直连 |
| `fastapi/app/core/llm.py` | `ChatOpenAI` 工厂：注入 `x-opencode-session`、`httpx.Client(trust_env=False)` |
| `fastapi/app/core/db.py` | SQLAlchemy Core + `text()` 原生 SQL、`q_all/q_one/q_page/tx` |
| `fastapi/app/core/runtime_config.py` | **运行期配置三层 + 3 秒 TTL**（见 3.7） |
| `fastapi/app/rag/` | `store.py` 切片+检索主逻辑；`embedding.py` 纯 Python 512 维 hashing；`bge.py`/`milvus_store.py` 是可选分支 |

### 2.3 前端

| 路径 | 职责 |
|---|---|
| `vue/src/composables/useAgentChat.js` | **SSE 客户端核心**：解析 `start/step/delta/done/error`、按 `stepNo` upsert 时间线、中断与重连 |
| `vue/src/components/agent/AgentFloat.vue` | 全局悬浮助手（右下角入口） |
| `vue/src/components/agent/AgentStepTimeline.vue` | 执行时间线渲染 |
| `vue/src/components/agent/ReferenceChips.vue` | 引用条 |
| `vue/src/views/agent/chat.vue` | 全屏对话页 |
| `vue/src/views/system/ai/index.vue` | AI 设置台：模型 / RAG / Agent 编制 / HTTP 工具 |
| `vue/vite.config.js` | **代理顺序敏感**：`/api/agent` → 8000 必须在 `/api` → 8080 之前 |

### 2.4 其他

| 路径 | 说明 |
|---|---|
| `wms.sql` | 一期基础库全量（表 + 演示数据），`init-db.ps1` 导入 |
| `sql/05~07-*.sql` | 三期/四期增量脚本，见 1.2 |
| `scripts/smoke-test.ps1` | 端到端冒烟（含 Agent 对话） |
| `scripts/verify-operations.ps1` | 业务操作校验 |
| `docs/00~09-*.md` | 设计/架构/库表/契约/AI 设计/部署/源码精讲/操作手册/知识库 |
| `docs/ai-lecture.html` | 交互式源码讲解台（19 节点，点开看职责+真实代码） |
| `learning/mini_agent.py` | 零依赖最小 Agent（200 行），教学用，**不属于生产链路** |
| `demos/` | 录屏与演示素材（大量浏览器 profile 垃圾），**不要提交、不要引用** |

---

## 3. 架构铁律（违反即回滚）

### 3.1 数据库边界
- **只读**：`wms_stock`、`wms_stock_flow`、`wms_goods`、`wms_warehouse`、`wms_area`、`wms_location`、`wms_supplier`、`wms_customer`、`wms_category`、各类单据主/明细表。
- **可读写**：`ai_session`、`ai_message`、`ai_execution_step`、`ai_run`、`wms_kb_doc`、`wms_kb_chunk`、`sys_*` 配置表。
- **唯一业务写入**：`wms_inbound_order(+detail)`、`wms_outbound_order(+detail)`，且固定 `status=0`、`source='ai'`。

自查（只匹配 **SQL 字符串字面量**，应为空输出）：

```powershell
Select-String -Path fastapi\app\agent\*.py, fastapi\app\rag\*.py -Pattern '(?i)"(update|delete)\s+`?wms_stock'
```

> 别用「裸关键词」搜：`registry.py` 等文件的中文注释里写着"绝不 UPDATE / DELETE wms_stock"，会误报。上面的双引号前缀只命中真正会执行的 SQL。

### 3.2 AI 只建草稿，不落账
AI 只能生成 `status=0` 草稿单，人工审核才生效。**不许**为了"跑通流程"把状态改成 1，不许调 Java 的审核接口。

### 3.3 可用量口径全项目唯一
```python
available = quantity - frozen_qty   # 库存粒度 = 库位 × 商品 × 批次
```
任何新工具、新技能、新报表都必须用这一口径。**历史教训**：`query_stock` 按仓库过滤、`suggest_replenishment` 曾全仓加总，导致两个专家对同一商品给出"可用 40"和"可用 50"，模型只能如实报矛盾 —— **口径冲突是工具设计者的责任，模型消除不了**。

### 3.4 出库草稿必须整单校验
按 `(location_id, goods_id, batch_no)` 聚合后逐组校验，任一组不足则**整单拒绝并回滚**，返回中文原因（例：`库位[A-01-01] 商品[65W 氮化镓充电器] 可用 300 不足 400，已拒绝整单创建`）。不许部分成功。

### 3.5 工具返回紧凑 JSON 字符串
统一 `{"ok":true,...}` / `{"ok":false,"message":"中文原因"}`；列表裁剪给 `truncated=true`；`MAX_ROWS=50`。**禁止 `SELECT *`**，禁止把整表塞进上下文。

### 3.6 引用必须过白名单
`references.py` 的 `ALLOWED_PATHS` 是唯一入口，`MAX_ITEMS=8`。新增可点路径要同时改这里，否则前端点了 404。

### 3.7 配置走运行期配置，不硬编码
优先级：`sys_llm_config`（默认模型）→ `sys_ai_setting`（RAG 开关/召回条数/历史条数）→ `sys_agent_config`（每个 agent 的启用/模型/温度/轮次/prompt 覆盖）→ `.env` 兜底。
3 秒 TTL 缓存，管理员改完**最多 3 秒生效、不用重启**。新增开关请走 `runtime_config`，不要直接读 `settings`。

### 3.8 外部 HTTP 工具默认禁私网
`http_tool.py` 对私网/环回默认拒绝（防 SSRF）。放行必须显式 `allow_private`，或把主机写进 `sys_ai_setting.http_tool_allow_hosts`。**不要为了调试把默认值改成放行。**

### 3.9 密钥只进 `.env`
`LLM_API_KEY`、JWT secret 不写进代码、不进前端、不进 docs、不进 git。`.env` 已在 `.gitignore`。

---

## 4. 代码约定

### Python
- **注释与提示词一律中文**，函数 docstring 写"为什么这么做"而非"做了什么"。
- 工具用 `@tool` 装饰，**docstring 就是给模型看的提示词**（首行说能力，次行说什么时候用，再补参数与一个例子）。
- 同步 SQLAlchemy 调用**必须** `await asyncio.to_thread(...)`，否则卡死事件循环、其他专家的时间线帧全堵住。
- 新依赖需说明理由；`requirements.txt` 保持最小集（当前 11 个包，无 numpy/torch/faiss）。

### Java
- 分层：`controller → service → mapper`；MyBatis-Plus，逻辑删除字段 `delFlag`（0 正常 / 1 删除）。
- 统一响应包装与全局异常处理；新接口必须能被 `docs/04-接口契约.md` 描述。
- 编译目标 `--release 21`（本机 JDK 25 编译、21 运行）。

### Vue
- `<script setup>` + Composition API；Element Plus 组件 + Tailwind 原子类。
- 流式对话**只用** `useAgentChat.js`，不要在组件里手写 `EventSource`/`fetch` 解析。
- 新增页面挂到 `vue/src/router`，菜单走系统菜单表。

### 命名
- Agent key：小写下划线（`stock_agent`、`skill_stock_health_report`）。
- 表：`wms_*` 业务 / `ai_*` 会话与执行 / `sys_*` 配置。
- 单号：`RK`/`CK` + `yyyyMMdd` + 4 位当日流水（`RK202611190001`），**必须与 Java 一致**。

---

## 5. 改 AI 层的对齐清单（最容易漏）

### 5.1 加一个工具（5 处）
- [ ] `tools_xxx.py` 写 `@tool` 函数 + 中文 docstring（首行能力 / 使用时机 / 参数 / 例子）
- [ ] 函数内先用 `q_page`/`q_all` 拿数，裁剪到 `MAX_ROWS`，返回紧凑 JSON
- [ ] `registry.py` 对应 agent 的 `tools` 列表加 `{"name","label","description"}`
- [ ] 若新文件：`tool_registry.py` / `supervisor.py` 的 import 与工具清单同步
- [ ] `prompts.py` 对应专家提示词里提一句（不提模型可能想不起来用）
- [ ] 验证：`/api/agent/team` 能看到新工具；跑一次对话，`GET /steps` 里出现 `tool_start` 且 `toolName` 正确

### 5.2 加一个专家（6 处）
- [ ] `registry.py:13` `TEAM` 加条目（`key`/`label`/`role:"worker"`/`tools`/`description`）
- [ ] `prompts.py` 加该专家的系统提示词
- [ ] `supervisor.py` 的专家映射（key → 提示词 / 工具集）里挂上
- [ ] `EXPERT_DESCRIPTIONS` 写三段式招聘启事：①我是谁+我有什么数据 ②什么样的问法找我（直接抄用户原话）③参数怎么填+例子
- [ ] `workers.py` 无需改（通用循环），除非要特殊轮次
- [ ] 验证：问一个只有它能答的问题，看 `delegate` 帧的 `agentName` 是否是它

### 5.3 加一个技能（4 处）
- [ ] `skills.py` 写 `async def`，内部 `asyncio.gather` 调**裸工具**（不走 LLM）
- [ ] `conclusion` 用 f-string **确定性拼接**，不要让模型自由发挥
- [ ] `registry.py` 加 `role:"skill"` 条目 + 内部查询清单
- [ ] 单个查询失败要记进 `failed` 并继续出报告（不许整份失败）
- [ ] 验证：耗时应在**百毫秒级**；若到秒级说明误调了 LLM

### 5.4 改提示词（3 注意）
- [ ] 派活提示词只输出"派谁 + 一句 task"，保持短（`PLANNER_MAX_TOKENS=200`）
- [ ] 回答提示词要组织完整答案（`ANSWER_MAX_TOKENS=600`）
- [ ] 专家提示词要照章办事（`WORKER_TEMPERATURE=0.1`、`WORKER_MAX_TOKENS=450`）

### 5.5 编排预算（改前先看：这些数字是踩出来的，不是拍的）

| 常量 | 值 | 位置 | 放大它的代价 |
|---|---|---|---|
| `PLANNER_MAX_TOKENS` | 200 | `supervisor.py:121` | 派活变啰嗦，首帧变慢 |
| `ANSWER_MAX_TOKENS` | 600 | `supervisor.py:122` | 回答变长，末段流式时间拉长 |
| `WORKER_TEMPERATURE` | 0.1 | `workers.py:27` | 专家开始"发挥"，结论不可复现 |
| `WORKER_MAX_TOKENS` | 450 | `workers.py:28` | 专家摘要变长，挤占回答上下文 |
| `FINDING_PER_LIMIT` | 800 | `supervisor.py:123` | 单专家结论挤掉其他专家 |
| `FINDING_TOTAL_LIMIT` | 2400 | `supervisor.py:124` | 给回答模型的上下文超预算 |
| `max_expert_rounds` | 2 | `config.py:47` | 多一轮分派 = 多一轮完整 LLM 往返（+5~8s） |
| `max_tool_rounds` | 2 | `config.py:48` | 专家多查一轮（+2~4s），但能救回"查错筛选条件" |
| `recursion_limit` | 40 | `supervisor.py:581` | LangGraph 兜底护栏，调高只是延后失控 |
| `MAX_ROWS` | 50 | `tools_alert.py:19` | 行数进上下文，直接推高时延 |
| `MAX_ITEMS` | 8 | `references.py:28` | 引用条塞满前端 |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 420 / 80 | `rag/store.py:28` | 切片太碎丢上下文，太粗降召回精度 |
| `DIM` | 512 | `rag/embedding.py:22` | 改它必须**重建全部向量**，否则 query 与 document 不在同一空间 |
| 配置缓存 TTL | 3s | `core/runtime_config.py` | 调大 = 管理员改完等更久才生效 |

---

## 6. 验证与自检

### 6.1 三层验证
```powershell
# ① 服务活着
curl.exe -s http://127.0.0.1:8000/health

# ② 编制正确（12 条目：1 manager + 8 worker + 3 skill）
curl.exe -s http://127.0.0.1:8000/api/agent/team

# ③ 端到端冒烟
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke-test.ps1
```

### 6.2 看一次对话的真相
```sql
-- 这次运行怎么走的
SELECT id, status, agents_used, tool_calls, duration_ms FROM ai_run ORDER BY id DESC LIMIT 5;
-- 时间线（前端回放就看这张表）
SELECT step_no, step_type, agent_name, tool_name, status, duration_ms
FROM ai_execution_step WHERE message_id = ? ORDER BY step_no;
```

### 6.3 健康的时延形状（参考基线）

| 场景 | 首帧 `step` | 首字 TTFB | 总时延 | 专家/工具 |
|---|---|---|---|---|
| 单专家「65W 充电器还有多少？」 | ~0.65s | ~18s | **~20s** | 1 / 2 |
| 双专家「中央仓够不够？不够给补货建议」 | ~0.6s | ~21s | **~24s** | 2 / 3~5 |
| 技能「出库存健康日报」 | 快 | 快 | **< 1s** | 0 / 5（并行） |

首帧 `step` 应在 1 秒内出现；若 5 秒无任何帧，先查 SSE 链路而不是模型。

### 6.4 判断"AI 没干活"的三条
1. 有问题 → 没 `plan`/`delegate` 帧：主管提示词或 `EXPERT_DESCRIPTIONS` 没覆盖该问法。
2. 有 `delegate` → 没有 `tool_start`：专家 docstring 没说清"什么时候用"，或该工具没进 `registry.py`。
3. 有工具结果但答案答非所问：`findings` 裁剪过度（`FINDING_PER_LIMIT=800` / 合计 2400）或口径不一致。

---

## 7. 排错速查（都是真踩过的）

| 现象 | 根因 | 修法 |
|---|---|---|
| `400 MissingSessionID` | 少了 `x-opencode-session` 请求头 | `core/llm.py` 已默认注入；自写客户端也要带，值任意非空 |
| 请求挂住 / 120s 超时 | 走了本机 Clash(7897) 系统代理 | `run.py` 设 `NO_PROXY` + `llm.py` 用 `trust_env=False`；自写脚本要 `ProxyHandler({})` 禁用 |
| `FileNotFoundError` 抛在 `ssl.py` 里 | Windows urllib 读注册表 IE 代理（死端口） | 同上，显式禁用代理 |
| `HTTP Error 403` | 网关套了 Cloudflare，默认 `Python-urllib/x.y` UA 被拦 | 自定义 `User-Agent`（如 `curl/8.7.1`） |
| `pip install` 403 | 环境变量 `UV_DEFAULT_INDEX` 指向清华源 | 加 `-i https://pypi.org/simple` |
| `IncompleteRead` / 读超时 | 网关 Content-Length 偶发不匹配；`TimeoutError` 是 `OSError` 子类**不在** `URLError` 下 | 重试 4 次 + 退避；捕获 `HTTPError/URLError/HTTPException/TimeoutError/ConnectionError` |
| 首字 6~20s | 专家分派是多轮 LLM 调用 | 属正常；要降压就上技能 |
| 端口占用 / "端口空了但 mvn 还在重试" | 父进程（mvn/npm 包装壳）没退 | `stop-all.ps1 -Kill`（会连父进程一起收） |
| `start-all.ps1` 报"未找到可用 JDK" | `JAVA_HOME` 无效，且 `C:\Program Files\Java\jdk-*` 下没有 `bin\javac.exe` | 设 `$env:JAVA_HOME` 指向真实 JDK，或用 `-SkipJava` 单独起 |
| 路由串了（"够不够"进了预警专家） | 关键词互相包含（`"不够"` ⊂ `"够不够"`） | 触发词按**最具体者先判**，别留子串关系 |

---

## 8. 已知不一致 / TODO（发现请顺手修，别照抄）

1. `fastapi/README.md` 仍写"1 主管 + **4** 专家"，实际是 **8 专家 + 3 技能**（`registry.py:13`）。以本文件为准。
2. `scripts/start-all.ps1` 的 JDK 已改为**自动探测**（`JAVA_HOME` → `C:\Program Files\Java\jdk-*` 取版本最高者）。若机器上装了多个 JDK 而想指定，仍以 `$env:JAVA_HOME` 为准。
3. `demos/` 含大量浏览器 profile 与录屏中间产物，应在 `.gitignore` 中排除，不要引用。
4. `docs/07-AI助手源码精讲.md` 与 `docs/ai-lecture.html` 讲的是**二期骨架**（7 专家/3 技能）；三期 RAG、四期动态 Agent、HTTP 工具是后加的，文档未覆盖 —— 讲 RAG 请以 `docs/09-知识库与AI设置.md` + `app/rag/store.py` 为准。
5. `milvus_store.py` / `bge.py` 是预留分支，默认不走；当前向量库落在 MySQL（`wms_kb_chunk.embedding` JSON），**无外部服务依赖**。

---

## 9. 不要做的事

- ❌ 让 AI 直接 `UPDATE`/`DELETE` 库存，或让 AI 把草稿单审核通过。
- ❌ 用 AI 直接写 SQL 执行（`Text-to-SQL`）—— 所有数据访问必须是参数化工具，SQL 写死在工具里。
- ❌ 把 `LLM_API_KEY`、JWT secret 写进代码 / 前端 / docs。
- ❌ 为了"更聪明"引入 numpy / torch / faiss / 外部向量库 —— 当前 RAG 纯 Python 是为了零依赖可离线。
- ❌ 改 `vite.config.js` 里 `/api/agent` 与 `/api` 的代理顺序。
- ❌ 在工具里 `SELECT *`、不裁剪、不返回 `ok` 字段。
- ❌ 在 async 路由里直接调同步 SQL（会堵死事件循环）。
- ❌ 提交 `demos/`、`*.log`、`.venv/`、`target/`、`node_modules/`、`fastapi/data/kb_idf.json` 之类的产物。
- ❌ 未经确认改表结构 —— 增量一律新建 `sql/0X-*.sql`，保持幂等（`IF NOT EXISTS` / `INSERT IGNORE`）。

---

## 10. 交付前自检（提交/回答前逐条过）

- [ ] `/health` 三字段正常（`status=ok`、`model` 正确、`db=ok`）
- [ ] `/api/agent/team` 条目数与 `registry.py` 的 `TEAM` 一致
- [ ] 新工具/新专家已过第 5 节对齐清单
- [ ] 自查命令（3.1）无输出 —— 没有改库存的语句
- [ ] 跑过一次真实对话，`GET /steps` 时间线形状合理（`plan → delegate → tool_start/end → summary → answer`）
- [ ] 没提交产物文件，没泄露密钥
- [ ] 若改了行为，同步更新对应 docs（`docs/05-AI-Agent设计.md` 或 `docs/09-知识库与AI设置.md`）
