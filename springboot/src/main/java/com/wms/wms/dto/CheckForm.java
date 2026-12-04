package com.wms.wms.dto;

import lombok.Data;

import java.util.List;

/** 盘点单创建入参。 */
@Data
public class CheckForm {

    private Long warehouseId;

    /** full全盘 partial抽盘 */
    private String checkType;

    /** 指定库位（为空表示整仓） */
    private List<Long> locationIds;

    private String remark;
}
