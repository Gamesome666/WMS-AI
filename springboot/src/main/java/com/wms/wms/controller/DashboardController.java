package com.wms.wms.controller;

import com.wms.common.Result;
import com.wms.wms.service.DashboardService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/** 数据看板 /api/wms/dashboard */
@RestController
@RequestMapping("/api/wms/dashboard")
@RequiredArgsConstructor
public class DashboardController {

    private final DashboardService dashboardService;

    @GetMapping("/overview")
    public Result<Map<String, Object>> overview() {
        return Result.ok(dashboardService.overview());
    }

    @GetMapping("/trend")
    public Result<List<Map<String, Object>>> trend(@RequestParam(required = false, defaultValue = "7") Integer days) {
        return Result.ok(dashboardService.trend(days));
    }

    @GetMapping("/category-stock")
    public Result<List<Map<String, Object>>> categoryStock() {
        return Result.ok(dashboardService.categoryStock());
    }

    @GetMapping("/warehouse-stock")
    public Result<List<Map<String, Object>>> warehouseStock() {
        return Result.ok(dashboardService.warehouseStock());
    }

    @GetMapping("/todo")
    public Result<Map<String, Object>> todo() {
        return Result.ok(dashboardService.todo());
    }

    @GetMapping("/recent-flow")
    public Result<List<Map<String, Object>>> recentFlow(@RequestParam(required = false, defaultValue = "10") Integer limit) {
        return Result.ok(dashboardService.recentFlow(limit));
    }
}
