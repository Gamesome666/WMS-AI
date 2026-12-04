package com.wms.system.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.system.entity.SysMenu;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

/** 菜单 Mapper（路由树 / 权限标识均走联表）。 */
@Mapper
public interface SysMenuMapper extends BaseMapper<SysMenu> {

    /** 当前用户角色关联的目录(M)+菜单(C)，按 parent_id / order_num 升序。 */
    @Select("""
            SELECT DISTINCT m.*
            FROM sys_menu m
            JOIN sys_role_menu rm ON rm.menu_id = m.menu_id
            JOIN sys_user_role ur ON ur.role_id = rm.role_id
            WHERE ur.user_id = #{userId}
              AND m.menu_type IN ('M', 'C')
              AND m.status = 1
            ORDER BY m.parent_id, m.order_num, m.menu_id
            """)
    List<SysMenu> selectRouterMenusByUserId(@Param("userId") Long userId);

    /** 全部目录+菜单（admin 角色直接全量）。 */
    @Select("""
            SELECT m.*
            FROM sys_menu m
            WHERE m.menu_type IN ('M', 'C') AND m.status = 1
            ORDER BY m.parent_id, m.order_num, m.menu_id
            """)
    List<SysMenu> selectAllRouterMenus();

    /** 当前用户的权限标识（去空、去重由 SQL + 服务层共同保证）。 */
    @Select("""
            SELECT DISTINCT m.perms
            FROM sys_menu m
            JOIN sys_role_menu rm ON rm.menu_id = m.menu_id
            JOIN sys_user_role ur ON ur.role_id = rm.role_id
            WHERE ur.user_id = #{userId}
              AND m.status = 1
              AND m.perms IS NOT NULL
              AND TRIM(m.perms) <> ''
            """)
    List<String> selectPermsByUserId(@Param("userId") Long userId);

    /** 全部启用菜单的权限标识（admin 角色）。 */
    @Select("""
            SELECT DISTINCT m.perms
            FROM sys_menu m
            WHERE m.status = 1
              AND m.perms IS NOT NULL
              AND TRIM(m.perms) <> ''
            """)
    List<String> selectAllPerms();

    /** 子菜单数量（删除前校验）。 */
    @Select("SELECT COUNT(1) FROM sys_menu WHERE parent_id = #{menuId}")
    long countChildren(@Param("menuId") Long menuId);
}
