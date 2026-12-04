package com.wms.wms.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 库存分页查询入参。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class StockQuery extends PageQuery {

    private Long warehouseId;

    private Long areaId;

    private Long locationId;

    private Long goodsId;

    /** 库位编码 / 商品编码 / 商品名称 */
    private String keyword;

    private String batchNo;

    /** 临期天数：expiry_date 在 [今天, 今天+n] 内 */
    private Integer expiringDays;
}
