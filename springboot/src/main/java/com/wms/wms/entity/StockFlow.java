package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 库存流水 wms_stock_flow */
@Data
@TableName("wms_stock_flow")
public class StockFlow {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** in/out/transfer/adjust/check/freeze/unfreeze */
    private String bizType;

    /** 来源单号 */
    private String bizOrderNo;

    private Long warehouseId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    /** 正增负减 */
    private BigDecimal changeQty;

    private BigDecimal beforeQty;

    private BigDecimal afterQty;

    private String operator;

    private String remark;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;
}
