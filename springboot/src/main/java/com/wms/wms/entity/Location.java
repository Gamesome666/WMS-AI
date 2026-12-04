package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** 库位 wms_location */
@Data
@TableName("wms_location")
public class Location {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long warehouseId;

    private Long areaId;

    private String locationCode;

    private String locationName;

    /** shelf货架 pallet托盘 floor地堆 */
    private String locationType;

    /** 容量上限 */
    private BigDecimal maxCapacity;

    /** 1可用 0禁用 */
    private Integer status;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
