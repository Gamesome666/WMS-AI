package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.InboundForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.service.InboundService;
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

/** 入库单 /api/wms/inbound */
@RestController
@RequestMapping("/api/wms/inbound")
@RequiredArgsConstructor
public class InboundController {

    private final InboundService inboundService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(inboundService.page(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(inboundService.detail(id));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody InboundForm form) {
        return Result.ok(inboundService.create(form));
    }

    @PutMapping("/{id}")
    public Result<Void> update(@PathVariable Long id, @RequestBody InboundForm form) {
        inboundService.update(id, form);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        inboundService.delete(id);
        return Result.ok();
    }

    @PostMapping("/{id}/submit")
    public Result<Void> submit(@PathVariable Long id) {
        inboundService.submit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/audit")
    public Result<Void> audit(@PathVariable Long id) {
        inboundService.audit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/void")
    public Result<Void> voidOrder(@PathVariable Long id) {
        inboundService.voidOrder(id);
        return Result.ok();
    }
}
