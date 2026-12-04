package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** Agent / subagent 编排配置 sys_agent_config */
@Data
@TableName("sys_agent_config")
public class AgentConfig {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** stock_agent / skill_xxx …，与 Python registry 的 key 一致 */
    private String agentKey;

    private String agentLabel;

    /** worker=专家（内部跑工具循环） / skill=复合技能（不调 LLM） */
    private String role;

    /** 0 则主管不再分派给它 */
    private Integer enabled;

    /** 留空跟随默认模型 */
    private String modelOverride;

    private BigDecimal temperature;

    /** 专家内部工具轮次上限 */
    private Integer maxRounds;

    /** 留空用代码内置 prompt */
    private String systemPrompt;

    /** 工具名清单快照，只读展示 */
    private String toolsJson;

    /** 主管路由提示词 */
    private String dispatchHint;

    private Integer dispatchOrder;

    private String remark;

    private LocalDateTime createTime;

    private LocalDateTime updateTime;
}
