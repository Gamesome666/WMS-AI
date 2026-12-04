package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.wms.wms.entity.Customer;
import org.apache.ibatis.annotations.Mapper;

/** 客户 */
@Mapper
public interface CustomerMapper extends BaseMapper<Customer> {
}
