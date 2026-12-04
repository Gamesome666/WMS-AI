package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 入库单 wms_inbound_order */
@Data
@TableName("wms_inbound_order")
public class InboundOrder {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** RK + yyyyMMdd + 4位流水 */
    private String orderNo;

    private Long warehouseId;

    private Long supplierId;

    /** purchase采购 return退货 other其他 */
    private String orderType;

    /** 0草稿 1待审核 2已入库 3已作废 */
    private Integer status;

    private BigDecimal totalQty;

    private BigDecimal totalAmount;

    private String creator;

    private Long creatorId;

    private String auditor;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime auditTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime inboundTime;

    /** manual人工 ai AI草稿 */
    private String source;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
