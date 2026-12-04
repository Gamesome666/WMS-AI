package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wms.wms.entity.CheckOrder;
import com.wms.wms.entity.FreezeOrder;
import com.wms.wms.entity.Supplier;
import com.wms.wms.mapper.CheckOrderMapper;
import com.wms.wms.mapper.FreezeOrderMapper;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.mapper.SupplierMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 库存预警：低库存 / 超储 / 临期 / 汇总。 */
@Service
@RequiredArgsConstructor
public class AlertService {

    private final GoodsMapper goodsMapper;
    private final StockMapper stockMapper;
    private final SupplierMapper supplierMapper;
    private final FreezeOrderMapper freezeOrderMapper;
    private final CheckOrderMapper checkOrderMapper;

    /** 低库存：SUM(quantity) < safety_stock_min。 */
    public List<Map<String, Object>> lowStock(Long warehouseId) {
        return goodsMapper.selectLowStock(warehouseId, suggestSupplierName());
    }

    /** 超储：SUM(quantity) > safety_stock_max 且 safety_stock_max > 0。 */
    public List<Map<String, Object>> overStock(Long warehouseId) {
        return goodsMapper.selectOverStock(warehouseId, suggestSupplierName());
    }

    /** 临期：0 <= DATEDIFF(expiry_date, CURDATE()) <= days 且 quantity > 0。 */
    public List<Map<String, Object>> expiring(Integer days) {
        int d = (days == null || days < 0) ? 30 : days;
        return stockMapper.selectExpiring(d);
    }

    /** 预警汇总计数。 */
    public Map<String, Object> summary() {
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("lowStock", lowStock(null).size());
        res.put("overStock", overStock(null).size());
        res.put("expiring", expiring(30).size());
        res.put("frozen", countFreezeActive());
        res.put("checkPending", countCheckRunning());
        return res;
    }

    public long countLowStock(Long warehouseId) {
        return lowStock(warehouseId).size();
    }

    public long countOverStock(Long warehouseId) {
        return overStock(warehouseId).size();
    }

    public long countExpiring(int days) {
        return expiring(days).size();
    }

    public long countFreezeActive() {
        Long count = freezeOrderMapper.selectCount(Wrappers.<FreezeOrder>lambdaQuery()
                .eq(FreezeOrder::getStatus, 1));
        return count == null ? 0L : count;
    }

    public long countCheckRunning() {
        Long count = checkOrderMapper.selectCount(Wrappers.<CheckOrder>lambdaQuery()
                .eq(CheckOrder::getStatus, 1));
        return count == null ? 0L : count;
    }

    /** 商品档案无供应商字段，按契约取任一启用供应商作为建议补货对象。 */
    private String suggestSupplierName() {
        List<Supplier> list = supplierMapper.selectList(Wrappers.<Supplier>lambdaQuery()
                .eq(Supplier::getStatus, 1)
                .orderByAsc(Supplier::getId)
                .last("LIMIT 1"));
        return list.isEmpty() ? null : list.get(0).getSupplierName();
    }
}
