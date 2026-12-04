package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 出库单明细入参。 */
@Data
public class OutboundDetailForm {

    private Long goodsId;

    private Long locationId;

    private String batchNo;

    private BigDecimal quantity;

    private BigDecimal price;

    private String remark;
}
