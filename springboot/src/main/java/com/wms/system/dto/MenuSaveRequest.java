package com.wms.system.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

/** 菜单新增 / 修改请求。 */
@Data
public class MenuSaveRequest {

    /** 新增时为空，修改时必填 */
    private Long menuId;

    @NotBlank(message = "菜单名称不能为空")
    private String menuName;

    /** 父菜单ID，0 为顶级 */
    private Long parentId;

    private Integer orderNum;

    private String path;

    /** 组件路径（相对 views），目录填 Layout */
    private String component;

    private String query;

    /** 0否 1是 */
    private Integer isFrame;

    /** 0否 1是 */
    private Integer isCache;

    /** M目录 C菜单 F按钮 */
    private String menuType;

    /** 1显示 0隐藏 */
    private Integer visible;

    /** 1正常 0停用 */
    private Integer status;

    private String perms;

    private String icon;

    private String redirect;
}
