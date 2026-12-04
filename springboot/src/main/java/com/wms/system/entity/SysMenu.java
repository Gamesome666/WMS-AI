package com.wms.system.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 菜单表 sys_menu。
 * <p>该表没有 del_flag，删除为物理删除，因此不受全局逻辑删除影响。</p>
 */
@Data
@TableName("sys_menu")
public class SysMenu {

    @TableId(type = IdType.AUTO)
    private Long menuId;

    private String menuName;

    /** 父菜单ID，0 为顶级 */
    private Long parentId;

    private Integer orderNum;

    /** 路由路径：顶级带 /，子级为路径段 */
    private String path;

    /** 组件路径（相对 views），目录为 Layout */
    private String component;

    /** 路由参数 */
    private String query;

    /** 是否外链 0否 1是 */
    private Integer isFrame;

    /** 是否缓存 0否 1是 */
    private Integer isCache;

    /** M目录 C菜单 F按钮 */
    private String menuType;

    /** 1显示 0隐藏 */
    private Integer visible;

    /** 1正常 0停用 */
    private Integer status;

    /** 权限标识，如 system:user:list */
    private String perms;

    private String icon;

    private String redirect;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime createTime;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private LocalDateTime updateTime;
}
