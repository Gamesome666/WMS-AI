package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/** 库区 wms_area */
@Data
@TableName("wms_area")
public class Area {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 所属仓库 */
    private Long warehouseId;

    private String areaCode;

    private String areaName;

    /** normal常温 cold冷藏 hazard危化 return退货 */
    private String areaType;

    /** 温区说明 */
    private String temperature;

    private Integer status;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
