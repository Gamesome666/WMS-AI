package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;

/** 出库单明细 wms_outbound_detail */
@Data
@TableName("wms_outbound_detail")
public class OutboundDetail {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long orderId;

    private Long goodsId;

    private Long locationId;

    private String batchNo;

    private BigDecimal quantity;

    private BigDecimal price;

    private BigDecimal amount;

    private String remark;
}
