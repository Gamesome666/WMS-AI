package com.wms.common;

import lombok.Data;

import java.util.ArrayList;
import java.util.List;

/** 分页响应体。 */
@Data
public class PageResult<T> {
    private long total;
    private List<T> list = new ArrayList<>();
    private long pageNum;
    private long pageSize;

    public static <T> PageResult<T> of(long total, List<T> list, long pageNum, long pageSize) {
        PageResult<T> p = new PageResult<>();
        p.total = total;
        p.list = list == null ? new ArrayList<>() : list;
        p.pageNum = pageNum;
        p.pageSize = pageSize;
        return p;
    }

    /** 由 MyBatis-Plus 分页对象直接转换（兼容 Page / selectMapsPage 返回的 IPage）。 */
    public static <T> PageResult<T> of(com.baomidou.mybatisplus.core.metadata.IPage<T> page) {
        return of(page.getTotal(), page.getRecords(), page.getCurrent(), page.getSize());
    }
}
