# 智能仓储 WMS + 仓储多 AI Agent

> 一套**真业务 + 真 AI** 的智能仓储系统：Spring Boot 把仓库里"人、货、场、单"跑通，再配一支 5 人 AI 团队，用一句中文查库存、看单据、做预警分析、代建草稿单。

---

## 这套系统是什么

| 组成 | 技术底座 | 面向谁 | 解决什么 |
|---|---|---|---|
| **WMS 管理后台** | Java 21 · Spring Boot 3.5.9 · MyBatis-Plus · MySQL | 仓库管理员 | 全流程单据作业与库存管控 |
| **仓储多 Agent 服务** | Python · FastAPI · LangChain / LangGraph · DeepSeek | 所有登录用户 | 一句中文完成查询、分析、代建草稿 |
| **统一前端** | Vue 3.5 · Vite 7 · Element Plus · Pinia · Tailwind 4 | 管理员 / 普通用户 | 管理端动态菜单 + 用户前台，一套代码两种身份 |

三块共享同一个 MySQL 与同一套 JWT 登录态：**Java 管业务读写，Python 管 AI 调度，前端对接两个后端**。

---

## 亮点

### 业务侧

- **三级仓储结构**：仓库 → 库区 → 库位，配合商品分类、商品档案（安全库存上下限、批次、保质期）、供应商、客户
- **完整单据闭环**：入库/出库走「草稿 → 待审核 → 已完成」人工审核流；审核通过的瞬间库存与流水同步更新（`@Transactional` 保证）
- **四类库存作业**：移库、库存调整（盘盈盘亏）、库存盘点、冻结/解冻（在库量与可用量分离）
- **预警与看板**：低库存 / 超储 / 临期自动亮灯；一屏看库存概况、7/30 天趋势、待办单据
- **权限体系**：用户 / 角色 / 菜单三级，JWT + Token 黑名单退出，**菜单由后端动态下发**，加页面不用改前端

### AI 侧

- **1 位调度主管 + 4 位领域专家**（库存 / 单据 / 预警 / 统计），LangChain **子智能体模式**：主管把专家当工具调，上下文隔离
- **执行过程全透明**：聊天页内嵌步骤时间线——主管分派 → 专家接手 → 每次工具调用的开始/完成/结果摘要/单步耗时，实时滚动；回答完成折叠成一行统计（「已协同 2 位专家 · 5 次工具调用 · 12.3s」），历史会话可回放
- **记忆落库不丢**：会话、消息、执行步骤全在 MySQL，多会话管理，服务重启照常续聊
- **SSE 逐字流式**：打字机效果，随时可中断
- **写操作有边界**：AI 只生成 `status=0` 草稿单（`source='ai'`），出库前逐行校验可用库存，**永不直接改库存表**，生效仍走人工审核

---

## 快速开始

### 0. 前置

JDK 21+ · Maven 3.9+ · Python 3.11+ · Node 20+ · MySQL 8+

### 1. 建库

```powershell
mysql -uroot -p060615 --default-character-set=utf8mb4 -e "source wms.sql"
```

> 脚本含 29 张表 + 完整演示数据（2 仓库 / 15 库位 / 12 商品 / 16 行库存 / 各状态单据 / 3 个账号）

### 2. Java 后端（:8080）

```powershell
$env:JAVA_HOME='C:\Program Files\Java\jdk-21'; $env:PATH="$env:JAVA_HOME\bin;$env:PATH"
cd springboot
mvn -DskipTests spring-boot:run
```

### 3. Python Agent 服务（:8000）

```powershell
cd fastapi
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.org/simple
.\.venv\Scripts\python.exe run.py
```

`.env` 已内置 opencode go 网关与 `deepseek-v4.1-flash`，换成自己的 Key 即可。

### 4. 前端（:5173）

```powershell
cd vue
npm install
npm run dev
```

打开 <http://127.0.0.1:5173>

### 演示账号

| 账号 | 密码 | 身份 |
|---|---|---|
| `admin` | `123456` | 超级管理员（全部功能） |
| `keeper` | `123456` | 仓库管理员（业务 + 库存 + AI） |
| `user` | `123456` | 普通用户（用户前台 + AI） |

---

## 跟一遍：一句话在系统里的旅程

> 输入：**「中央仓的充电器还够不够？不够的给个补货建议。」**

1. 前端发起 SSE → FastAPI 先把提问落库，再取该会话全部历史拼进主管上下文
2. 调度主管判断这是"库存 + 预警"复合问题，先后分派**库存查询专家**与**预警分析专家**
3. 库存专家调 `query_stock`（join 商品/仓库/库位，算 `在库量 − 冻结量`）；预警专家对照安全库存线列缺口，联动供应商给建议补货量——每次工具调用都在时间线上实时冒出
4. 主管把两份结论整合成 Markdown 表格，逐字流式输出：「哪些够、哪些缺、缺多少、找谁补」

全程十几秒，数据全部来自真实库表，没有一处编造。

---

## AI 助手（二期）

**8 位内置专家 + 3 个技能 + 1 个 MCP Server + Milvus 向量知识库（bge-small-zh · 512 维）**，并可在页面上**填表新增自定义专家、把外部 HTTP 接口注册成工具**（无需改代码）。主 Agent 负责拆解与分派，专家并行执行：

| 类别 | 成员 |
|---|---|
| 主管 | `main_agent` 调度主管 |
| 专家 | 库存查询 · 单据管理 · 预警分析 · 统计分析 · 库位与作业 · 效期与质检 · 主数据（建分类/查主数据） · **知识库（RAG 问答）** |
| 技能 | **库存健康日报** · **补货计划** · **单据流水线巡检**（内部并行编排，不额外消耗 LLM 轮次） |
| 工具 | 库存/流水/库位结构 · 六类单据查询 · 补货建议 · 趋势结构 · 库位占用与上架建议 · 效期风险与批次追溯 · **商品/库位/仓库/供应商/客户检索** · 建入库/出库草稿 |
| MCP | `python -m app.mcp_server`（stdio）暴露 4 个工具，可被 Claude Desktop / Cursor 直接接入，配置见 `fastapi/mcp.json` |
| 自定义专家 | `sys_agent_def` / `sys_tool` / `sys_agent_tool` 三张表 + 运行期动态装配：在弹窗里填「名称 / 何时调用 / 提示词 / 绑定工具」即可上线一位新专家，主管 3 秒内就能派到它（内置示例：`aging_agent` 库龄专家、`return_agent` 退货处理专家） |
| 知识库自助 | 文档的新建 / 编辑 / 上传 / 停用 / 删除 / 切片预览 / 单篇重建全在页面上完成；停用立即移出检索（Milvus 召回后用 chunk_id 回查 MySQL 二次过滤） |
| 外部系统接入 | `sys_http_tool` + `sys_http_tool_log`：在页面上把外部接口注册成工具（`GET http://host/api/stock?sku={sku}`），绑定给专家即可调用；私网默认拦截、白名单可选、全量审计，内置「测试」按钮可直接打一次真接口 |

**五个产品级特性**

1. **执行过程全透明**：时间线逐条展示「任务拆解 → 专家并行分派 → 每次工具调用与耗时 → 汇总」，结束后折叠成「已协同 2 位专家 · 4 次工具调用 · 36.8s」，可回放。
2. **浮动助手**：右下角悬浮球，任意业务页可唤起；支持拖动、三档缩放（360×460 / 420×600 / 560×760）、最小化、Esc 关闭，位置记忆到 localStorage。
3. **结论可点即达**：AI 回答带结构化引用（`references`），如 `[65W 氮化镓充电器] [A-01-01 实时库存] [低库存预警] [入库单 RK202611190003]`，点击直接跳到已按该条件筛选好的页面。
4. **能力可配置**：模型、已有专家的提示词/模型/轮次、新增专家、知识库语料、外部 HTTP 接口，五类都能在「AI 设置」页自助完成；写入型工具（`create_category` / `create_inbound_draft` / `create_outbound_draft`）在工具目录里带红标「写」，绑定时一眼看清权限边界。
5. **能接外部系统**：把 TMS / SRM / 供应商门户的接口注册成 HTTP 工具，填 `{sku}` 这类占位符即可让专家填参调用；默认拒绝——只允许 http/https、不跟重定向、强制超时、输出裁剪、**私网地址默认拦截**，每次调用写审计日志。

![知识库文档管理](docs/assets/ai-settings-kb.png)

![自定义 Agent：填表新增一位专家](docs/assets/agent-def-dialog.png)

![试运行：调用链 + 结论](docs/assets/agent-tryrun.png)

![HTTP 工具：外部接口即工具](docs/assets/ai-http-tools.png)


**AI 写边界**：只创建 `status=0, source='ai'` 的草稿单，出库前逐行校验可用量；代码中不存在任何 `UPDATE/DELETE wms_stock`。批次管理商品缺批次时自动生成 `AUTO+时间戳` 批次并在结果里标注。

**AI 草稿在哪看**：单据管理 → 入库单/出库单。有三种找法：① 单号旁的紫色「AI 草稿」标签；② 搜索区「来源」筛选选 *AI 草稿*；③ 点搜索区右侧紫色「⭐ AI 草稿 N」按钮一键过滤。

---

**数据看板**（真实库数据：12 种商品 / 7,480 件 / 254,590 元 / 3 低库存 / 2 临期 / 8 待办）

![浮动助手](docs/assets/float-open.png)

**AI 草稿在入库单里的样子**（来源筛选 + 单号旁内联紫色标签）

![AI 草稿](docs/assets/inbound-ai-draft.png)

**数据看板**

![数据看板](docs/assets/dashboard.png)

**AI 执行过程时间线**（任务拆解 4.0s → 双专家并行分派 → 工具调用 4ms → 返回 2 条）

![执行时间线](docs/assets/agent-timeline.png)

**AI 最终答复**（折叠成「已协同 2 位专家 · 4 次工具调用 · 36.8s」，Markdown 表格给出缺口与补货量）

![AI 答复](docs/assets/agent-answer.png)

**实时库存**（仓库/库区/库位三级级联筛选、临期过滤、CSV 导出）

![实时库存](docs/assets/stock-list.png)

**普通用户工作台**（同一套代码的另一种身份：无管理菜单，AI 助手已开通、库存查询按权限显示"未开通"）

![用户前台](docs/assets/portal.png)

---

## 验收结果（已在真实环境实测）

| 验收项 | 结果 | 证据 |
|---|---|---|
| 三端构建 | ✅ | `mvn compile` 137 源文件 BUILD SUCCESS · `npm run build` 0 error · `python -c import app.main` ok |
| 登录 / 权限 / 动态菜单 | ✅ | 28 条路由下发，name 全局唯一，`/system` 分支字段逐项一致 |
| 入库闭环 | ✅ | 草稿→提交→审核后库存精确 +10（710→720），流水 `before/after` 正确 |
| 出库可用量校验 | ✅ | 超量整单拒绝：`库位[A-01-01] 商品[65W 氮化镓充电器] 可用 0 不足 999999` |
| 移库 / 调整 / 冻结 / 盘点 | ✅ | 16/16 断言通过（源减目标增、盘亏 -2、冻结 ±15 且不超可用、盘点差异落库 180→177） |
| 账实一致 | ✅ | 库存合计 7480 == 流水累计 7480（期初建账 + 9 条业务流水） |
| 预警口径 | ✅ | 低库存 3 条（gap=60、建议补 510）、超储 excess=1740、临期 2 条（酸奶剩 7 天） |
| Token 黑名单 | ✅ | 退出后旧 Token 立即 401 |
| AI 单轮对话 | ✅ | 真实 LLM：2 专家 / 4 次工具 / 36.8s；时间线 20 步、101 个流式片段 |
| AI 写边界 | ✅ | 仅生成 `status=0, source='ai'` 草稿；出库草稿库存不足整单拒绝且无落库 |
| 记忆与回放 | ✅ | 消息/步骤落 MySQL，重启续聊；历史消息可回放执行过程 |

复现脚本：`scripts/init-db.ps1`、`scripts/smoke-test.ps1`、`scripts/verify-operations.ps1`

---

## 工程结构

```
智能仓储WMS/
├── docs/                     # 7 份文档
│   ├── 01-项目设计文档.md
│   ├── 02-系统架构文档.md
│   ├── 03-数据库设计.md
│   ├── 04-接口契约.md
│   ├── 05-AI-Agent设计.md
│   ├── 06-部署与运维.md
│   ├── 07-AI助手源码精讲.md   # 手把手拆解 AI 助手的实现（11 章）
│   └── ai-lecture.html        # 交互式讲解页：点节点看源码
├── learning/                 # 教学用最小实现
│   └── mini_agent.py         # 200 行讲完 Agent 内核，零依赖可跑
├── wms.sql                   # 建库脚本（29 表 + 演示数据）
├── springboot/               # Java 21 + Spring Boot 3.5.9
│   └── src/main/java/com/wms/
│       ├── common/           # Result / PageResult / 全局异常
│       ├── config/           # MyBatis-Plus / CORS / BCrypt
│       ├── security/         # JWT / 拦截器 / Token 黑名单
│       ├── system/           # 认证、用户、角色、菜单
│       └── wms/              # 16 个业务 Controller + 库存核心
├── fastapi/                  # Python AI 服务
│   └── app/
│       ├── core/             # 配置 / DB / LLM
│       ├── agent/            # 主管 + 4 专家 + 15 个工具
│       └── routers/          # 会话 / SSE 对话
└── vue/                      # Vue 3 前端
    └── src/
        ├── layout/ router/ stores/   # 动态菜单与布局
        ├── views/                    # 21 个页面
        ├── api/ utils/
```

---

## 文档索引

| 文档 | 内容 |
|---|---|
| [01 项目设计](docs/01-项目设计文档.md) | 背景、角色、范围、功能设计、验收标准 |
| [02 系统架构](docs/02-系统架构文档.md) | 拓扑、分层、时序图、安全、性能、扩展点 |
| [03 数据库设计](docs/03-数据库设计.md) | 29 张表逐字段说明、索引、运维 SQL |
| [04 接口契约](docs/04-接口契约.md) | 全部 REST + SSE 事件协议（三端唯一依据） |
| [05 AI Agent 设计](docs/05-AI-Agent设计.md) | 子智能体模式、15 个工具、编排流程、SSE |
| [06 部署运维](docs/06-部署与运维.md) | 启动步骤、故障排查、备份、生产化清单 |
| [07 AI 助手源码精讲](docs/07-AI助手源码精讲.md) | **手把手拆解**：SSE 入口 → 专家即工具 → LangGraph 编排 → 工人内循环 → 工具/技能 → 流式汇总；含实跑日志逐帧对照、5 个改造练习、3 天学习路径 |
| [AI 讲解台（网页）](docs/ai-lecture.html) | 交互式源码解剖：19 个流程节点，点开看职责、真实代码、设计取舍和踩过的坑 |
| [mini_agent.py](learning/mini_agent.py) | 零依赖最小实现（200 行）：主管 + 3 专家 + 3 工具 + 流式，`python learning/mini_agent.py` 直接跑 |

---

## 技术清单

| 层 | 技术 |
|---|---|
| Java | Java 21、Spring Boot 3.5.9、MyBatis-Plus 3.5.12、MySQL 9.3、JJWT 0.12、BCrypt |
| Python | FastAPI、SQLAlchemy(Core)、LangChain 1.x、LangGraph、langchain-openai、PyMySQL |
| 前端 | Vue 3.5、Vite 7、Element Plus、Tailwind CSS 4、Pinia、Axios、markdown-it、ECharts |
| 模型 | `deepseek-v4.1-flash`（OpenAI 兼容协议，换供应商只改 `.env`） |

---

## 关键设计取舍

| 取舍 | 选择 | 理由 |
|---|---|---|
| 为什么两个后端 | Java 管事务，Python 管 LLM | 运行时特征相反，硬塞一体代价更高 |
| 为什么 AI 只写草稿 | `status=0` + 人工审核 | 出错可回退，权限边界清晰 |
| 为什么按"库位×商品×批次"存库存 | 唯一键去重 | 物理上杜绝重复账 |
| 为什么可用量 = 在库量 − 冻结量 | 冻结货不可出 | 质检/临期品必须能被锁住 |
| 为什么出库整单拒绝而非部分出 | 作业是整单拣货 | 半张单反而要人工对账 |
| 为什么用 SSE 不用 WebSocket | 单向流式足够 | HTTP 语义简单、易穿透代理 |
| 为什么菜单动态下发 | `sys_menu` 驱动路由 | 加页面不发版前端 |
