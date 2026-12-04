package com.wms.wms.dto;

import lombok.Data;

import java.util.List;

/** 入库单新增/修改入参。 */
@Data
public class InboundForm {

    private Long warehouseId;

    private Long supplierId;

    /** purchase/return/other */
    private String orderType;

    /** manual/ai */
    private String source;

    private String remark;

    private List<InboundDetailForm> details;
}
