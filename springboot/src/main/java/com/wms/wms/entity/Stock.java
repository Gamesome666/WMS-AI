package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

/** 实时库存(按 库位+商品+批次) wms_stock */
@Data
@TableName("wms_stock")
public class Stock {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long warehouseId;

    private Long areaId;

    private Long locationId;

    private Long goodsId;

    private String batchNo;

    /** 在库量 */
    private BigDecimal quantity;

    /** 冻结量 */
    private BigDecimal frozenQty;

    private LocalDate productionDate;

    private LocalDate expiryDate;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime lastInTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime lastOutTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
