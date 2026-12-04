package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.AdjustForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.service.AdjustService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/** 库存调整 /api/wms/adjust */
@RestController
@RequestMapping("/api/wms/adjust")
@RequiredArgsConstructor
public class AdjustController {

    private final AdjustService adjustService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(adjustService.page(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(adjustService.detail(id));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody AdjustForm form) {
        return Result.ok(adjustService.create(form));
    }

    @PostMapping("/{id}/audit")
    public Result<Void> audit(@PathVariable Long id) {
        adjustService.audit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/void")
    public Result<Void> voidOrder(@PathVariable Long id) {
        adjustService.voidOrder(id);
        return Result.ok();
    }
}
