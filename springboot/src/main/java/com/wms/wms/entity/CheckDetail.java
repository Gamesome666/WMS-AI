package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;

/** 盘点明细 wms_check_detail */
@Data
@TableName("wms_check_detail")
public class CheckDetail {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long checkId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    /** 账面数量（快照） */
    private BigDecimal bookQty;

    /** 实盘数量 空=未盘 */
    private BigDecimal actualQty;

    /** actualQty - bookQty */
    private BigDecimal diffQty;

    private String remark;
}
