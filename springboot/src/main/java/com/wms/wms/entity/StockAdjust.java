package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 库存调整单 wms_stock_adjust */
@Data
@TableName("wms_stock_adjust")
public class StockAdjust {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** TZ + yyyyMMdd + 4位流水 */
    private String orderNo;

    private Long warehouseId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    /** profit盘盈 loss盘亏 */
    private String adjustType;

    /** 创建时快照 */
    private BigDecimal beforeQty;

    /** 调整数量(正数) */
    private BigDecimal adjustQty;

    private BigDecimal afterQty;

    private String reason;

    /** 0草稿 2已调整 3已作废 */
    private Integer status;

    private String creator;

    private Long creatorId;

    private String auditor;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime auditTime;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
