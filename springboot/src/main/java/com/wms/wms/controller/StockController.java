package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.FlowQuery;
import com.wms.wms.dto.StockQuery;
import com.wms.wms.service.StockService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/** 库存 /api/wms/stock */
@RestController
@RequestMapping("/api/wms/stock")
@RequiredArgsConstructor
public class StockController {

    private final StockService stockService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(StockQuery q) {
        return Result.ok(stockService.page(q));
    }

    /** 按商品汇总（不分页） */
    @GetMapping("/summary")
    public Result<List<Map<String, Object>>> summary(@RequestParam(required = false) Long warehouseId) {
        return Result.ok(stockService.summary(warehouseId));
    }

    @GetMapping("/flow/page")
    public Result<PageResult<Map<String, Object>>> flowPage(FlowQuery q) {
        return Result.ok(stockService.flowPage(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(stockService.detail(id));
    }
}
