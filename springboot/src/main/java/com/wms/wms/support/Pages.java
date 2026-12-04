package com.wms.wms.support;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.wms.common.PageResult;

/** 把 MyBatis-Plus 的 IPage 转成统一分页响应体。 */
public final class Pages {

    private Pages() {
    }

    public static <T> PageResult<T> of(IPage<T> page) {
        return PageResult.of(page.getTotal(), page.getRecords(), page.getCurrent(), page.getSize());
    }
}
