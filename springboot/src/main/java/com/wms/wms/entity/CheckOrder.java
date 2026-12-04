package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/** 库存盘点单 wms_check_order */
@Data
@TableName("wms_check_order")
public class CheckOrder {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** PD + yyyyMMdd + 4位流水 */
    private String orderNo;

    private Long warehouseId;

    /** full全盘 partial抽盘 */
    private String checkType;

    /** 0草稿 1盘点中 2已完成 3已作废 */
    private Integer status;

    private Integer totalItems;

    private Integer diffItems;

    private String creator;

    private Long creatorId;

    private String checker;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime checkTime;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
