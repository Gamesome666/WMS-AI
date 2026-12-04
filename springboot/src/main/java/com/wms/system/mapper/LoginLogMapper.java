package com.wms.system.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.system.entity.LoginLog;
import org.apache.ibatis.annotations.Mapper;

/** 登录日志 Mapper。 */
@Mapper
public interface LoginLogMapper extends BaseMapper<LoginLog> {
}
