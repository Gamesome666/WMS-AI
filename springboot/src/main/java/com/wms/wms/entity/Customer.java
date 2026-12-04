package com.wms.wms.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/** 客户 wms_customer */
@Data
@TableName("wms_customer")
public class Customer {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String customerCode;

    private String customerName;

    private String contact;

    private String phone;

    private String email;

    private String address;

    private Integer status;

    private String remark;

    private Integer delFlag;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
