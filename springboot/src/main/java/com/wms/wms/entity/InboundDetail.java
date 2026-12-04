package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;

/** 入库单明细 wms_inbound_detail */
@Data
@TableName("wms_inbound_detail")
public class InboundDetail {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long orderId;

    private Long goodsId;

    private Long locationId;

    private String batchNo;

    private BigDecimal quantity;

    private BigDecimal price;

    private BigDecimal amount;

    private LocalDate productionDate;

    private LocalDate expiryDate;

    private String remark;
}
