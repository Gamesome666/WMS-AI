package com.wms.system.vo;

import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.Data;

import java.util.List;

/**
 * 前端动态路由节点（/api/auth/menus）。
 * <p>顶级 path 形如 "/system"，子级 path 为单段（如 "user"）；component 原样透传，
 * 目录固定为 "Layout"；name 由 path 生成大驼峰且保证全局唯一。</p>
 */
@Data
@JsonInclude(JsonInclude.Include.NON_NULL)
public class RouteVO {

    /** 路由名（唯一，router.addRoute 依赖） */
    private String name;

    private String path;

    /** "Layout" 表示布局容器，其余映射 src/views/&lt;component&gt;.vue */
    private String component;

    private String redirect;

    private MetaVO meta;

    private List<RouteVO> children;
}
