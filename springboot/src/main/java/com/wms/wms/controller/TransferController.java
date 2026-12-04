package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.dto.TransferForm;
import com.wms.wms.service.TransferService;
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

/** 移库作业 /api/wms/transfer */
@RestController
@RequestMapping("/api/wms/transfer")
@RequiredArgsConstructor
public class TransferController {

    private final TransferService transferService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(OrderQuery q) {
        return Result.ok(transferService.page(q));
    }

    @GetMapping("/{id}")
    public Result<Map<String, Object>> detail(@PathVariable Long id) {
        return Result.ok(transferService.detail(id));
    }

    @PostMapping
    public Result<Map<String, Object>> create(@RequestBody TransferForm form) {
        return Result.ok(transferService.create(form));
    }

    @PutMapping("/{id}")
    public Result<Void> update(@PathVariable Long id, @RequestBody TransferForm form) {
        transferService.update(id, form);
        return Result.ok();
    }

    @PostMapping("/{id}/audit")
    public Result<Void> audit(@PathVariable Long id) {
        transferService.audit(id);
        return Result.ok();
    }

    @PostMapping("/{id}/void")
    public Result<Void> voidOrder(@PathVariable Long id) {
        transferService.voidOrder(id);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        transferService.delete(id);
        return Result.ok();
    }
}
