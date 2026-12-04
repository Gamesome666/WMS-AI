-- ---------------------------------------------------------------------------
-- 07 · L2-b HTTP 工具：把外部系统接口注册成 Agent 可调用的工具
--
-- 设计取舍
--   1. 工具名进入 `sys_tool`（impl_type='http'），所以「自定义 Agent 勾工具」的
--      UI 与 L2-a 完全复用，不改前端多选组件。
--   2. 参数不建第四张表：从 URL/Body 模板里的 {占位符} 自动推导，
--      param_hints 只是给每个参数补一句中文说明（影响 LLM 填参准确率）。
--   3. 每次调用都落 sys_http_tool_log，企业交付时能回答「这条结论是哪个外部系统给的」。
--   4. 私网/环回默认禁止（防 SSRF），要接自家内网 API 必须显式开 allow_private
--      或把主机写进 sys_ai_setting.http_tool_allow_hosts 白名单。
--
-- 幂等：可重复执行
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS sys_http_tool (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    tool_name     VARCHAR(64)  NOT NULL COMMENT 'LLM 看到的工具名（snake_case）',
    label         VARCHAR(64)  NOT NULL DEFAULT '' COMMENT '页面显示名',
    description   TEXT         NULL COMMENT '何时调用：主管/专家靠这段决定用不用',
    method        VARCHAR(8)   NOT NULL DEFAULT 'GET',
    url_template  VARCHAR(512) NOT NULL COMMENT '支持 {param} 占位符',
    headers_json  TEXT         NULL COMMENT '{"X-Api-Key":"{key}"}',
    query_json    TEXT         NULL COMMENT '默认查询参数 {"pageSize":"5"}，同样支持占位符',
    body_template TEXT         NULL COMMENT 'POST/PUT 的 body，支持占位符',
    param_hints   TEXT         NULL COMMENT '{"keyword":"商品编码或名称"}，给 LLM 的参数说明',
    response_path VARCHAR(128) NOT NULL DEFAULT '' COMMENT '取 JSON 子路径，如 data.list',
    timeout_ms    INT          NOT NULL DEFAULT 8000,
    max_chars     INT          NOT NULL DEFAULT 4000 COMMENT '回传给模型的字符上限',
    read_only     TINYINT      NOT NULL DEFAULT 1 COMMENT '0=会改外部数据，页面上标「写」',
    allow_private TINYINT      NOT NULL DEFAULT 0 COMMENT '1=允许访问私网/环回地址',
    status        VARCHAR(16)  NOT NULL DEFAULT 'published' COMMENT 'draft/published/disabled',
    enabled       TINYINT      NOT NULL DEFAULT 1,
    created_by    VARCHAR(64)  NOT NULL DEFAULT '',
    create_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_http_tool (tool_name),
    KEY idx_http_status (status, enabled)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT '外部 HTTP 接口注册表（L2-b）';

CREATE TABLE IF NOT EXISTS sys_http_tool_log (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    tool_name   VARCHAR(64)  NOT NULL,
    agent_key   VARCHAR(64)  NOT NULL DEFAULT '',
    url         VARCHAR(1024) NOT NULL DEFAULT '',
    method      VARCHAR(8)   NOT NULL DEFAULT 'GET',
    status_code INT          NOT NULL DEFAULT 0,
    ok          TINYINT      NOT NULL DEFAULT 0,
    duration_ms INT          NOT NULL DEFAULT 0,
    resp_chars  INT          NOT NULL DEFAULT 0,
    error       VARCHAR(500) NOT NULL DEFAULT '',
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_http_log_tool (tool_name, id),
    KEY idx_http_log_time (create_time)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT 'HTTP 工具调用审计';

-- 全局开关（与 sys_ai_setting 其它键同构：key/value/remark）
INSERT INTO sys_ai_setting (setting_key, setting_value, remark)
SELECT 'http_tool_enabled', '1', 'HTTP 工具总开关（0=全部停用，主管看不到任何外部工具）'
WHERE NOT EXISTS (SELECT 1 FROM sys_ai_setting WHERE setting_key = 'http_tool_enabled');

INSERT INTO sys_ai_setting (setting_key, setting_value, remark)
SELECT 'http_tool_allow_hosts', '', '主机白名单，逗号分隔；填了就只允许这些主机（支持 .suffix.com 后缀匹配）'
WHERE NOT EXISTS (SELECT 1 FROM sys_ai_setting WHERE setting_key = 'http_tool_allow_hosts');

INSERT INTO sys_ai_setting (setting_key, setting_value, remark)
SELECT 'http_tool_allow_private', '0', '是否允许访问私网/环回地址（127.0.0.1、10.x、192.168.x…）'
WHERE NOT EXISTS (SELECT 1 FROM sys_ai_setting WHERE setting_key = 'http_tool_allow_private');

INSERT INTO sys_ai_setting (setting_key, setting_value, remark)
SELECT 'http_tool_timeout_ms', '8000', 'HTTP 工具默认超时（毫秒），单工具可覆盖'
WHERE NOT EXISTS (SELECT 1 FROM sys_ai_setting WHERE setting_key = 'http_tool_timeout_ms');
