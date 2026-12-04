package com.wms.wms.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 单据分页查询通用入参（入库/出库/移库/调整/盘点/冻结共用）。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class OrderQuery extends PageQuery {

    private String orderNo;

    private Integer status;

    private Long warehouseId;

    /** profit/loss（调整单专用） */
    private String adjustType;

    private Long goodsId;

    /** yyyy-MM-dd 或 yyyy-MM-dd HH:mm:ss */
    private String beginTime;

    private String endTime;

    /** 来源：manual 人工 / ai AI 草稿（入库、出库支持） */
    private String source;
}
