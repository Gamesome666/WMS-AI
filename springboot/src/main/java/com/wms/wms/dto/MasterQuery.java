package com.wms.wms.dto;

import com.wms.common.PageQuery;
import lombok.Data;
import lombok.EqualsAndHashCode;

/** 主数据分页查询通用入参（仓库/库区/库位/分类/商品/供应商/客户共用）。 */
@Data
@EqualsAndHashCode(callSuper = true)
public class MasterQuery extends PageQuery {

    /** 编码/名称模糊 */
    private String keyword;

    /** 1启用 0停用 */
    private Integer status;

    private Long warehouseId;

    private Long areaId;

    private Long categoryId;

    /** normal/cold/hazard/return */
    private String areaType;
}
