package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 大模型接入配置 sys_llm_config（管理员在「AI 设置 → 模型配置」维护） */
@Data
@TableName("sys_llm_config")
public class LlmConfig {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 配置名称，如「opencode 默认」 */
    private String configName;

    /** openai-compatible / azure / ollama */
    private String provider;

    /** 含 /v1 的完整地址 */
    private String baseUrl;

    /** 明文存库；接口返回时打码 */
    private String apiKey;

    private String model;

    /** 留空表示用本地稀疏向量，不用 /embeddings */
    private String embeddingModel;

    private BigDecimal temperature;

    private Integer maxTokens;

    private Integer timeoutMs;

    private Integer isDefault;

    private Integer enabled;

    private String remark;

    private LocalDateTime createTime;

    private LocalDateTime updateTime;
}
