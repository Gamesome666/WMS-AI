package com.wms.wms.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 库存流水分页查询入参。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class FlowQuery extends PageQuery {

    private Long goodsId;

    /** in/out/transfer/adjust/check/freeze/unfreeze */
    private String bizType;

    private Long warehouseId;

    /** yyyy-MM-dd 或 yyyy-MM-dd HH:mm:ss */
    private String beginTime;

    private String endTime;
}
