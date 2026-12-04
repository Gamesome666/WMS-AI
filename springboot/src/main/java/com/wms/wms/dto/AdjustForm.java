package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 库存调整单新增入参。 */
@Data
public class AdjustForm {

    private Long warehouseId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    /** profit盘盈 loss盘亏 */
    private String adjustType;

    /** 正数 */
    private BigDecimal adjustQty;

    private String reason;
}
