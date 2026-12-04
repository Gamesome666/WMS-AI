package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;

/** 入库单明细入参。 */
@Data
public class InboundDetailForm {

    private Long goodsId;

    private Long locationId;

    private String batchNo;

    private BigDecimal quantity;

    private BigDecimal price;

    private LocalDate productionDate;

    private LocalDate expiryDate;

    private String remark;
}
