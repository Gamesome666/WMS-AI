package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 商品档案 wms_goods */
@Data
@TableName("wms_goods")
public class Goods {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String goodsCode;

    private String goodsName;

    private Long categoryId;

    private String spec;

    private String unit;

    private String barcode;

    private String brand;

    /** 安全库存下限 */
    private BigDecimal safetyStockMin;

    /** 安全库存上限(超储线) */
    private BigDecimal safetyStockMax;

    /** 保质期天数 0=不管控 */
    private Integer shelfLifeDays;

    /** 1批次管理 0不管控 */
    private Integer batchManaged;

    private BigDecimal purchasePrice;

    private BigDecimal salePrice;

    private String image;

    private Integer status;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
