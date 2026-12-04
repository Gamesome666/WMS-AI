package com.wms.system.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.system.entity.SysRole;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

/** 角色 Mapper。 */
@Mapper
public interface SysRoleMapper extends BaseMapper<SysRole> {

    /** 当前用户的角色标识集合（roleKey）。 */
    @Select("""
            SELECT r.role_key
            FROM sys_role r
            JOIN sys_user_role ur ON ur.role_id = r.role_id
            WHERE ur.user_id = #{userId} AND r.del_flag = 0
            ORDER BY r.role_sort, r.role_id
            """)
    List<String> selectRoleKeysByUserId(@Param("userId") Long userId);

    /** 当前用户的角色明细（含 roleId / roleName，用于用户列表展示）。 */
    @Select("""
            SELECT r.*
            FROM sys_role r
            JOIN sys_user_role ur ON ur.role_id = r.role_id
            WHERE ur.user_id = #{userId} AND r.del_flag = 0
            ORDER BY r.role_sort, r.role_id
            """)
    List<SysRole> selectByUserId(@Param("userId") Long userId);
}
