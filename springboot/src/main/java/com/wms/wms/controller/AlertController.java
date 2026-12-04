package com.wms.wms.controller;

import com.wms.common.Result;
import com.wms.wms.service.AlertService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/** 库存预警 /api/wms/alert */
@RestController
@RequestMapping("/api/wms/alert")
@RequiredArgsConstructor
public class AlertController {

    private final AlertService alertService;

    @GetMapping("/low-stock")
    public Result<List<Map<String, Object>>> lowStock(@RequestParam(required = false) Long warehouseId) {
        return Result.ok(alertService.lowStock(warehouseId));
    }

    @GetMapping("/over-stock")
    public Result<List<Map<String, Object>>> overStock(@RequestParam(required = false) Long warehouseId) {
        return Result.ok(alertService.overStock(warehouseId));
    }

    @GetMapping("/expiring")
    public Result<List<Map<String, Object>>> expiring(@RequestParam(required = false, defaultValue = "30") Integer days) {
        return Result.ok(alertService.expiring(days));
    }

    @GetMapping("/summary")
    public Result<Map<String, Object>> summary() {
        return Result.ok(alertService.summary());
    }
}
