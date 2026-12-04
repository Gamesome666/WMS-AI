package com.wms.common;

import lombok.Data;

/** 分页请求基类，所有分页查询 DTO 继承它。 */
@Data
public class PageQuery {
    private Long pageNum = 1L;
    private Long pageSize = 10L;

    public long safePageNum() {
        return pageNum == null || pageNum < 1 ? 1L : pageNum;
    }

    public long safePageSize() {
        long s = pageSize == null || pageSize < 1 ? 10L : pageSize;
        return Math.min(s, 500L);
    }
}
