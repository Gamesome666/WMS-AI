package com.wms.wms.dto;

import lombok.Data;

import java.util.List;

/** 出库单新增/修改入参。 */
@Data
public class OutboundForm {

    private Long warehouseId;

    private Long customerId;

    /** sale/transfer/other */
    private String orderType;

    /** manual/ai */
    private String source;

    private String remark;

    private List<OutboundDetailForm> details;
}
