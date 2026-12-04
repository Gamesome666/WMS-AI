package com.wms.system.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.system.entity.SysUser;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

/** 用户 Mapper。 */
@Mapper
public interface SysUserMapper extends BaseMapper<SysUser> {

    /**
     * 统计账号占用情况（含逻辑删除行）。
     * <p>sys_user.uk_username 是物理唯一键，逻辑删除不会释放账号，因此新增/改账号时按此口径校验。</p>
     */
    @Select("SELECT COUNT(1) FROM sys_user WHERE username = #{username}")
    long countByUsernameIncludeDeleted(@Param("username") String username);

    /** 统计账号占用情况，排除指定用户（编辑时用）。 */
    @Select("SELECT COUNT(1) FROM sys_user WHERE username = #{username} AND user_id <> #{userId}")
    long countByUsernameExcludeId(@Param("username") String username, @Param("userId") Long userId);
}
