package com.wms.wms.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 盘点明细实盘录入入参。 */
@Data
public class CheckDetailForm {

    /** wms_check_detail.id */
    private Long id;

    /** 实盘数量 */
    private BigDecimal actualQty;

    private String remark;
}
