package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.dto.OutboundForm;
import com.wms.wms.service.OutboundService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/** 出库单 /api/wms/outbound */
@RestController
@RequestMapping("/api/wms/outbound")
@RequiredArgsConstructor
public class OutboundController {

    private final OutboundService outboundService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(outboundService.page(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(outboundService.detail(id));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody OutboundForm form) {
        return Result.ok(outboundService.create(form));
    }

    @PutMapping("/{id}")
    public Result<Void> update(@PathVariable Long id, @RequestBody OutboundForm form) {
        outboundService.update(id, form);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        outboundService.delete(id);
        return Result.ok();
    }

    @PostMapping("/{id}/submit")
    public Result<Void> submit(@PathVariable Long id) {
        outboundService.submit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/audit")
    public Result<Void> audit(@PathVariable Long id) {
        outboundService.audit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/void")
    public Result<Void> voidOrder(@PathVariable Long id) {
        outboundService.voidOrder(id);
        return Result.ok();
    }
}
