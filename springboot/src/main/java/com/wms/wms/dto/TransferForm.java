package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 移库单新增/修改入参。 */
@Data
public class TransferForm {

    private Long warehouseId;

    private Long fromLocationId;

    private Long toLocationId;

    private Long goodsId;

    private String batchNo;

    private BigDecimal quantity;

    private String remark;
}
