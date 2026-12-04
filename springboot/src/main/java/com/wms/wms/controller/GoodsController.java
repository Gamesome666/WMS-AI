package com.wms.wms.controller;

import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Goods;
import com.wms.wms.service.GoodsService;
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
import java.util.Map;

/** 商品档案 /api/wms/goods */
@RestController
@RequestMapping("/api/wms/goods")
@RequiredArgsConstructor
public class GoodsController {

    private final GoodsService goodsService;

    @GetMapping("/page")
    public Result<PageResult<Map<String, Object>>> page(MasterQuery q) {
        return Result.ok(goodsService.page(q));
    }

    @GetMapping("/list")
    public Result<List<Goods>> list() {
        return Result.ok(goodsService.list());
    }

    @GetMapping("/{id}")
    public Result<Goods> detail(@PathVariable Long id) {
        return Result.ok(goodsService.getById(id));
    }

    @PostMapping
    public Result<Long> create(@RequestBody Goods goods) {
        return Result.ok(goodsService.create(goods));
    }

    @PutMapping
    public Result<Void> update(@RequestBody Goods goods) {
        goodsService.update(goods);
        return Result.ok();
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        goodsService.delete(id);
        return Result.ok();
    }
}
