package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Supplier;
import com.wms.wms.service.SupplierService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/** 供应商 /api/wms/supplier */
@RestController
@RequestMapping("/api/wms/supplier")
@RequiredArgsConstructor
public class SupplierController {

    private final SupplierService supplierService;

    @GetMapping("/page")
    public Result<PageResult<Supplier>> page(MasterQuery q) {
        return Result.ok(supplierService.page(q));
    }

    @GetMapping("/list")
    public Result<List<Supplier>> list() {
        return Result.ok(supplierService.list());
    }

    @GetMapping("/{id}")
    public Result<Supplier> detail(@PathVariable Long id) {
        return Result.ok(supplierService.getById(id));
    }

    @PostMapping
    public Result<Long> create(@RequestBody Supplier supplier) {
        return Result.ok(supplierService.create(supplier));
    }

    @PutMapping
    public Result<Void> update(@RequestBody Supplier supplier) {
        supplierService.update(supplier);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        supplierService.delete(id);
        return Result.ok();
    }
}
