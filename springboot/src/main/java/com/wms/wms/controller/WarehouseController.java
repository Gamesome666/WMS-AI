package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Warehouse;
import com.wms.wms.service.WarehouseService;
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

/** 仓库 /api/wms/warehouse */
@RestController
@RequestMapping("/api/wms/warehouse")
@RequiredArgsConstructor
public class WarehouseController {

    private final WarehouseService warehouseService;

    @GetMapping("/page")
    public Result<PageResult<Warehouse>> page(MasterQuery q) {
        return Result.ok(warehouseService.page(q));
    }

    @GetMapping("/list")
    public Result<List<Warehouse>> list() {
        return Result.ok(warehouseService.list());
    }

    @GetMapping("/{id}")
    public Result<Warehouse> detail(@PathVariable Long id) {
        return Result.ok(warehouseService.getById(id));
    }

    @PostMapping
    public Result<Long> create(@RequestBody Warehouse warehouse) {
        return Result.ok(warehouseService.create(warehouse));
    }

    @PutMapping
    public Result<Void> update(@RequestBody Warehouse warehouse) {
        warehouseService.update(warehouse);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        warehouseService.delete(id);
        return Result.ok();
    }
}
