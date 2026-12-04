-- ============================================================================
-- 三期：向量知识库（RAG）+ 管理员 AI 设置 建表脚本
-- 用法：mysql -uroot -p060615 --default-character-set=utf8mb4 -e "source sql/05-ai-settings.sql"
-- 幂等：全部 IF NOT EXISTS / INSERT IGNORE，可重复执行
-- ============================================================================
USE wms;

-- ---------------------------------------------------------------------------
-- 1. 知识库文档：一份 SOP / 制度 / 常见问题 = 一行
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `wms_kb_doc` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT,
  `doc_code`    VARCHAR(64)  NOT NULL COMMENT '文档编码（唯一，重复导入按编码覆盖）',
  `title`       VARCHAR(200) NOT NULL COMMENT '标题',
  `category`    VARCHAR(32)  NOT NULL DEFAULT 'sop' COMMENT 'sop/rule/faq/report',
  `source_path` VARCHAR(255) DEFAULT NULL COMMENT '来源文件路径（docs/xx.md）',
  `chunk_count` INT          NOT NULL DEFAULT 0 COMMENT '切片数',
  `enabled`     TINYINT      NOT NULL DEFAULT 1 COMMENT '1 参与检索 0 停用',
  `del_flag`    TINYINT      NOT NULL DEFAULT 0,
  `create_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_kb_doc_code` (`doc_code`),
  KEY `idx_kb_doc_cat` (`category`, `enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识库文档';

-- ---------------------------------------------------------------------------
-- 2. 知识库切片：向量存在 embedding 里（JSON 数组），检索时用余弦相似度
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `wms_kb_chunk` (
  `id`              BIGINT      NOT NULL AUTO_INCREMENT,
  `doc_id`          BIGINT      NOT NULL,
  `chunk_no`        INT         NOT NULL DEFAULT 1 COMMENT '同一文档内的序号',
  `content`         TEXT        NOT NULL COMMENT '切片正文',
  `token_len`       INT         NOT NULL DEFAULT 0 COMMENT '字符数',
  `embedding_model` VARCHAR(64) NOT NULL DEFAULT 'local-hash-512' COMMENT '向量模型标识',
  `dim`             INT         NOT NULL DEFAULT 512 COMMENT '向量维度',
  `norm`            DOUBLE      NOT NULL DEFAULT 0 COMMENT 'L2 范数（检索时省一次开方）',
  `embedding`       LONGTEXT    NOT NULL COMMENT '向量 JSON 数组，已 L2 归一化',
  `create_time`     DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_kb_chunk_doc` (`doc_id`),
  KEY `idx_kb_chunk_model` (`embedding_model`, `dim`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识库切片与向量';

-- ---------------------------------------------------------------------------
-- 3. 大模型配置：管理员可维护多条，只有一条 is_default=1 生效
--    api_key 明文存库（本地演示），接口层返回时打码
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_llm_config` (
  `id`           BIGINT       NOT NULL AUTO_INCREMENT,
  `config_name`  VARCHAR(64)  NOT NULL COMMENT '配置名称，如「opencode 默认」',
  `provider`     VARCHAR(32)  NOT NULL DEFAULT 'openai-compatible' COMMENT 'openai-compatible/azure/ollama',
  `base_url`     VARCHAR(255) NOT NULL COMMENT '含 /v1 的地址',
  `api_key`      VARCHAR(255) NOT NULL DEFAULT '',
  `model`        VARCHAR(64)  NOT NULL DEFAULT 'deepseek-v4.1-flash',
  `embedding_model` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '留空则用本地 hashing 向量',
  `temperature`  DECIMAL(3,2) NOT NULL DEFAULT 0.20,
  `max_tokens`   INT          NOT NULL DEFAULT 1600,
  `timeout_ms`   INT          NOT NULL DEFAULT 60000,
  `is_default`   TINYINT      NOT NULL DEFAULT 0,
  `enabled`      TINYINT      NOT NULL DEFAULT 1,
  `remark`       VARCHAR(255) DEFAULT NULL,
  `create_time`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_llm_default` (`is_default`, `enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='大模型接入配置';

-- ---------------------------------------------------------------------------
-- 4. Agent（含 subagent）编排：一行 = 一位专家/技能的主管侧配置
--    Python 启动时把 registry 默认值 upsert 进来，管理员改的是覆盖值
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_agent_config` (
  `id`             BIGINT       NOT NULL AUTO_INCREMENT,
  `agent_key`      VARCHAR(64)  NOT NULL COMMENT 'stock_agent / skill_xxx …',
  `agent_label`    VARCHAR(64)  NOT NULL,
  `role`           VARCHAR(16)  NOT NULL DEFAULT 'worker' COMMENT 'worker/skill',
  `enabled`        TINYINT      NOT NULL DEFAULT 1 COMMENT '0 则主管不再分派给它',
  `model_override` VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '留空跟随默认模型',
  `temperature`    DECIMAL(3,2) DEFAULT NULL COMMENT '留空跟随默认',
  `max_rounds`     INT          NOT NULL DEFAULT 2 COMMENT '专家内部工具轮次上限',
  `system_prompt`  TEXT         COMMENT '留空用代码内置 prompt',
  `tools_json`     TEXT         COMMENT '工具名清单快照（只读展示）',
  `dispatch_hint`  VARCHAR(255) DEFAULT NULL COMMENT '主管路由提示词，一句话说明什么问题时派它',
  `dispatch_order` INT          NOT NULL DEFAULT 100 COMMENT '越小越优先',
  `remark`         VARCHAR(255) DEFAULT NULL,
  `create_time`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_agent_key` (`agent_key`),
  KEY `idx_agent_enabled` (`enabled`, `dispatch_order`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Agent/subagent 编排配置';

-- ---------------------------------------------------------------------------
-- 5. AI 全局开关：RAG 开关、召回条数、向量模型等键值对
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sys_ai_setting` (
  `setting_key`   VARCHAR(64)  NOT NULL,
  `setting_value` VARCHAR(500) NOT NULL DEFAULT '',
  `value_type`    VARCHAR(16)  NOT NULL DEFAULT 'string' COMMENT 'string/int/bool/float',
  `remark`        VARCHAR(255) DEFAULT NULL,
  `update_time`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`setting_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 全局设置';

-- ---------------------------------------------------------------------------
-- 种子数据
-- ---------------------------------------------------------------------------
INSERT IGNORE INTO `sys_llm_config`
  (`config_name`, `provider`, `base_url`, `api_key`, `model`, `embedding_model`,
   `temperature`, `max_tokens`, `timeout_ms`, `is_default`, `enabled`, `remark`)
VALUES
  ('opencode-go 默认', 'openai-compatible', 'https://opencode.ai/inference/go/openai/v1',
   'oc_sk_xxxxxxxxxxxxxxxxxxxxxxxx', 'deepseek-v4.1-flash', '',
   0.20, 1600, 60000, 1, 1, '网关需带 x-opencode-session 头，代码已处理');

INSERT IGNORE INTO `sys_ai_setting` (`setting_key`, `setting_value`, `value_type`, `remark`) VALUES
  ('rag_enabled',        '1',    'bool',  '是否让 AI 检索知识库'),
  ('rag_top_k',          '4',    'int',   '每次召回切片数'),
  ('rag_min_score',      '0.18', 'float', '低于该余弦分数视为不相关'),
  ('embedding_provider', 'local','string','local=本地 hashing 向量；openai=用 LLM 配置里的 embedding_model 调 /embeddings'),
  ('chat_history_limit','10',   'int',   '带入对话的历史消息条数'),
  ('expert_parallel',    '1',   'bool',  '多位专家是否并行执行');

INSERT IGNORE INTO `sys_agent_config`
  (`agent_key`, `agent_label`, `role`, `enabled`, `max_rounds`, `dispatch_order`, `remark`) VALUES
  ('stock_agent',   '库存查询专家',   'worker', 1, 2, 10, '实时库存/流水/库位结构'),
  ('order_agent',   '单据管理专家',   'worker', 1, 2, 20, '六类单据查询 + 建入库/出库草稿'),
  ('alert_agent',   '预警分析专家',   'worker', 1, 2, 30, '低库存/超储/临期/补货'),
  ('stats_agent',   '统计分析专家',   'worker', 1, 2, 40, '趋势/结构/单据状态分布'),
  ('ops_agent',     '库位与作业专家', 'worker', 1, 2, 50, '库位占用/上架建议'),
  ('quality_agent', '效期与质检专家', 'worker', 1, 2, 60, '冻结单/效期分层/批次追溯'),
  ('master_agent',  '主数据专家',     'worker', 1, 2, 70, '建分类 + 商品/供应商/客户检索'),
  ('skill_stock_health_report',   '库存健康日报',   'skill', 1, 0, 80, '体检报告（内部并行编排）'),
  ('skill_replenishment_plan',    '补货计划',       'skill', 1, 0, 85, '低库存+供应商+建议量'),
  ('skill_order_pipeline_review', '单据流水线巡检', 'skill', 1, 0, 90, '各状态单据数+超期清单');

-- ---------------------------------------------------------------------------
-- 菜单：系统管理 → AI 设置
-- ---------------------------------------------------------------------------
INSERT IGNORE INTO `sys_menu`
  (`menu_id`, `menu_name`, `parent_id`, `order_num`, `path`, `component`, `is_frame`, `is_cache`,
   `menu_type`, `visible`, `status`, `perms`, `icon`)
VALUES
  (5, 'AI 设置', 1, 9, 'ai', 'system/ai/index', 1, 0, 'C', 1, 1, 'system:ai:list', 'Cpu');

INSERT IGNORE INTO `sys_role_menu` (`role_id`, `menu_id`) VALUES (1, 5);
