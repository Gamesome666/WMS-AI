package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 冻结单创建入参。 */
@Data
public class FreezeForm {

    private Long warehouseId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    private BigDecimal freezeQty;

    private String reason;
}
