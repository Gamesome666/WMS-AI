-- ============================================================================
-- 06 · 知识库自助管理（L1）+ Agent 动态注册（L2-a）
-- 幂等执行：mysql -uroot -p*** --default-character-set=utf8mb4 --force < 06-kb-agent-config.sql
--   （--force 让重复执行的 ALTER 报 1060 后继续；表用 IF NOT EXISTS 天然幂等）
-- ============================================================================
USE wms;

-- ---------------------------------------------------------------------------
-- 1) 知识库文档：正文入库，不再依赖磁盘文件
-- ---------------------------------------------------------------------------
ALTER TABLE wms_kb_doc
  ADD COLUMN content     LONGTEXT    NULL COMMENT '正文（Markdown）；文件导入时同步落一份，便于页面编辑' AFTER source_path,
  ADD COLUMN source_type VARCHAR(16) NOT NULL DEFAULT 'file' COMMENT 'file=扫描目录 / upload=上传 / manual=页面手写 / url=外部抓取' AFTER source_path,
  ADD COLUMN version     INT         NOT NULL DEFAULT 1 COMMENT '正文版本号，每次保存 +1' AFTER chunk_count,
  ADD COLUMN status      VARCHAR(16) NOT NULL DEFAULT 'published' COMMENT 'published=参与检索 / draft=仅保存不检索' AFTER version;

ALTER TABLE wms_kb_doc ADD KEY idx_kb_doc_status (status, enabled);

-- ---------------------------------------------------------------------------
-- 2) 工具目录：把代码里的内建工具镜像进来，管理员才能"看见 + 勾选"
--    impl_type=builtin 时 impl_ref 存 Python 侧注册名（默认同名）
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_tool (
  tool_name   VARCHAR(64)  NOT NULL COMMENT '工具名（LLM 看到的函数名）',
  label       VARCHAR(64)  NOT NULL COMMENT '中文名（页面展示）',
  description TEXT         NOT NULL COMMENT '给 LLM 的能力描述，决定何时被调用',
  args_schema TEXT         NULL     COMMENT '参数 JSON Schema',
  impl_type   VARCHAR(16)  NOT NULL DEFAULT 'builtin' COMMENT 'builtin / http / mcp',
  impl_ref    VARCHAR(255) NULL     COMMENT 'http: JSON{method,url,headers,map}；mcp: server url',
  write_access TINYINT     NOT NULL DEFAULT 0 COMMENT '1=写操作，挂给 Agent 时需显式授权',
  group_name  VARCHAR(32)  NOT NULL DEFAULT 'other' COMMENT 'stock/order/alert/stats/ops/quality/master/kb',
  enabled     TINYINT      NOT NULL DEFAULT 1,
  create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (tool_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 工具目录（内建工具由服务启动时自动同步）';

-- ---------------------------------------------------------------------------
-- 3) Agent 定义：管理员新建的「提示词级 Agent」，发布即生效，无需改代码重启
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_agent_def (
  id            BIGINT       NOT NULL AUTO_INCREMENT,
  agent_key     VARCHAR(64)  NOT NULL COMMENT '英文键，同时作为主管可调用的工具名',
  label         VARCHAR(64)  NOT NULL COMMENT '中文名',
  role          VARCHAR(16)  NOT NULL DEFAULT 'worker' COMMENT 'worker=可被主管派单',
  description   TEXT         NOT NULL COMMENT '派单描述：告诉主管什么情况下找它',
  system_prompt TEXT         NOT NULL COMMENT '专家 system prompt',
  model_override VARCHAR(64) NULL     COMMENT '空=沿用全局模型',
  temperature   DECIMAL(3,2) NULL     COMMENT '空=0.1',
  max_rounds    INT          NOT NULL DEFAULT 2 COMMENT '最多几轮工具调用',
  status        VARCHAR(16)  NOT NULL DEFAULT 'draft' COMMENT 'draft / published / disabled',
  builtin       TINYINT      NOT NULL DEFAULT 0 COMMENT '1=代码内置（不可删，只能停用）',
  created_by    VARCHAR(64)  NULL,
  create_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_agent_key (agent_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI Agent 定义（动态注册）';

-- ---------------------------------------------------------------------------
-- 4) Agent ↔ 工具
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sys_agent_tool (
  agent_key VARCHAR(64) NOT NULL,
  tool_name VARCHAR(64) NOT NULL,
  PRIMARY KEY (agent_key, tool_name),
  KEY idx_agt_tool (tool_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Agent 与工具的绑定关系';

-- ---------------------------------------------------------------------------
-- 5) 演示数据：一个可直接发布的示例 Agent（库龄健康度巡检）
--    —— 删掉也不影响功能，只是让管理员知道"填完长什么样"
-- ---------------------------------------------------------------------------
INSERT INTO sys_agent_def
  (agent_key, label, role, description, system_prompt, max_rounds, status, builtin, created_by)
VALUES (
  'aging_agent',
  '库龄专家',
  'worker',
  '当用户问「哪些货放太久」「库龄/周转天数」「滞销积压」「慢动销商品」时调用；先查库存与流水，再给出库龄分层与处理建议。',
  '你是 WMS 的库龄与周转分析专家。\n工作方式：\n1. 先用 query_stock 拉取库存（关注 update_time、可用量、批次），必要时用 query_stock_flow 看近期出入库；\n2. 按 30/60/90 天分层统计，指出超 90 天的积压 SKU 与金额；\n3. 给出处置建议（促销/调拨/退货/报损），并说明依据；\n4. 只引用工具返回的真实数据，不臆造商品与数字；用中文、结论先行、不超过 300 字。',
  2,
  'published',
  0,
  'seed'
)
ON DUPLICATE KEY UPDATE label = VALUES(label);

-- 给种子 Agent 绑定工具（否则发布后无法工作）
INSERT IGNORE INTO sys_agent_tool (agent_key, tool_name) VALUES
  ('aging_agent', 'query_stock'),
  ('aging_agent', 'query_stock_flow'),
  ('aging_agent', 'query_io_trend');
-- 示例：自定义专家（Prompt-only Agent），演示「填表即新增专家」
INSERT INTO sys_agent_def (agent_key, label, role, description, system_prompt, status, builtin)
SELECT 'return_agent', '退货处理专家', 'worker',
  '当用户问「退货怎么入库」「退货商品怎么处理」「客户退回的商品能不能再卖」「退货质检流程」时调用。',
  '你是 WMS 的退货处理专家。
工作方式：
1. 先用 search_knowledge_base 查退货相关口径；
2. 需要看实物库存时用 query_stock 按商品编码查；
3. 结论要区分「可再次销售」与「需报损/退供应商」两条路径，并说明质检节点；
4. 只引用工具返回数据，不臆造规则，中文回答不超过 250 字。',
  'published', 0
WHERE NOT EXISTS (SELECT 1 FROM sys_agent_def WHERE agent_key='return_agent');

INSERT IGNORE INTO sys_agent_tool (agent_key, tool_name) VALUES
  ('return_agent', 'search_knowledge_base'),
  ('return_agent', 'query_stock'),
  ('return_agent', 'query_goods_options');