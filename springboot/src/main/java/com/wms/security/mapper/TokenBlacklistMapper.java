package com.wms.security.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.security.TokenBlacklist;
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface TokenBlacklistMapper extends BaseMapper<TokenBlacklist> {
}
