package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.Data;

/** 前端动态路由的 meta 信息。 */
@Data
@JsonInclude(JsonInclude.Include.NON_NULL)
public class MetaVO {

    /** 菜单标题 */
    private String title;

    /** 图标名（Element Plus 图标组件名） */
    private String icon;

    /** visible === 0 时隐藏 */
    private Boolean hidden;

    /** 权限标识（目录通常没有） */
    private String permission;
}
