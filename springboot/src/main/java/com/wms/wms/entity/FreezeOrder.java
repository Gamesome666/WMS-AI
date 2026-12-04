package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 库存冻结单 wms_freeze_order */
@Data
@TableName("wms_freeze_order")
public class FreezeOrder {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** DJ + yyyyMMdd + 4位流水 */
    private String orderNo;

    private Long warehouseId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    private BigDecimal freezeQty;

    /** 1冻结中 2已解冻 */
    private Integer status;

    private String reason;

    private String creator;

    private Long creatorId;

    private String unfreezeBy;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime unfreezeTime;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
