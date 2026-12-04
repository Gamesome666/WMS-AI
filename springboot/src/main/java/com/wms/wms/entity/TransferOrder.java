package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 移库单 wms_transfer_order */
@Data
@TableName("wms_transfer_order")
public class TransferOrder {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** YK + yyyyMMdd + 4位流水 */
    private String orderNo;

    private Long warehouseId;

    private Long fromLocationId;

    private Long toLocationId;

    private Long goodsId;

    private String batchNo;

    private BigDecimal quantity;

    /** 0草稿 1待审核 2已移库 3已作废 */
    private Integer status;

    private String creator;

    private Long creatorId;

    private String auditor;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime auditTime;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
