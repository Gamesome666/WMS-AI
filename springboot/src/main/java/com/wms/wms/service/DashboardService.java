package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wms.wms.entity.CheckOrder;
import com.wms.wms.entity.FreezeOrder;
import com.wms.wms.entity.InboundOrder;
import com.wms.wms.entity.OutboundOrder;
import com.wms.wms.entity.StockAdjust;
import com.wms.wms.entity.TransferOrder;
import com.wms.wms.mapper.CheckOrderMapper;
import com.wms.wms.mapper.FreezeOrderMapper;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.InboundOrderMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.OutboundOrderMapper;
import com.wms.wms.mapper.StockAdjustMapper;
import com.wms.wms.mapper.StockFlowMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.mapper.TransferOrderMapper;
import com.wms.wms.mapper.WarehouseMapper;
import com.wms.wms.support.Nums;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 数据看板。 */
@Service
@RequiredArgsConstructor
public class DashboardService {

    private static final DateTimeFormatter DAY = DateTimeFormatter.ofPattern("yyyy-MM-dd");

    private final GoodsMapper goodsMapper;
    private final WarehouseMapper warehouseMapper;
    private final LocationMapper locationMapper;
    private final StockMapper stockMapper;
    private final StockFlowMapper stockFlowMapper;
    private final InboundOrderMapper inboundOrderMapper;
    private final OutboundOrderMapper outboundOrderMapper;
    private final TransferOrderMapper transferOrderMapper;
    private final StockAdjustMapper stockAdjustMapper;
    private final CheckOrderMapper checkOrderMapper;
    private final FreezeOrderMapper freezeOrderMapper;
    private final AlertService alertService;

    /** 概览。 */
    public Map<String, Object> overview() {
        Map<String, Object> totals = stockMapper.selectTotals();
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("goodsCount", count(goodsMapper.selectCount(null)));
        res.put("warehouseCount", count(warehouseMapper.selectCount(null)));
        res.put("locationCount", count(locationMapper.selectCount(null)));
        res.put("stockQty", Nums.dec(totals == null ? null : totals.get("qty")));
        res.put("stockAmount", Nums.dec(totals == null ? null : totals.get("amount")));
        res.put("frozenQty", Nums.dec(totals == null ? null : totals.get("frozenQty")));
        res.put("lowStockCount", alertService.countLowStock(null));
        res.put("overStockCount", alertService.countOverStock(null));
        res.put("expiringCount", alertService.countExpiring(30));
        res.put("todayInboundQty", todayQty("in"));
        res.put("todayOutboundQty", todayQty("out"));
        res.put("pendingInbound", count(inboundOrderMapper.selectCount(Wrappers.<InboundOrder>lambdaQuery()
                .eq(InboundOrder::getStatus, 1))));
        res.put("pendingOutbound", count(outboundOrderMapper.selectCount(Wrappers.<OutboundOrder>lambdaQuery()
                .eq(OutboundOrder::getStatus, 1))));
        return res;
    }

    /** 出入库趋势：无数据日期在 Java 侧补 0。 */
    public List<Map<String, Object>> trend(Integer days) {
        int d = (days == null || days <= 0) ? 7 : Math.min(days, 90);
        LocalDate start = LocalDate.now().minusDays(d - 1L);
        List<Map<String, Object>> rows = stockFlowMapper.selectTrend(start);
        Map<String, Map<String, Object>> byDate = new HashMap<>();
        if (rows != null) {
            for (Map<String, Object> row : rows) {
                Object key = row.get("d");
                if (key != null) {
                    byDate.put(key.toString(), row);
                }
            }
        }
        List<Map<String, Object>> result = new ArrayList<>();
        for (int i = 0; i < d; i++) {
            String date = start.plusDays(i).format(DAY);
            Map<String, Object> row = byDate.get(date);
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("date", date);
            item.put("inboundQty", row == null ? BigDecimal.ZERO : Nums.dec(row.get("inboundQty")));
            item.put("outboundQty", row == null ? BigDecimal.ZERO : Nums.dec(row.get("outboundQty")));
            item.put("inboundAmount", row == null ? BigDecimal.ZERO : Nums.dec(row.get("inboundAmount")));
            item.put("outboundAmount", row == null ? BigDecimal.ZERO : Nums.dec(row.get("outboundAmount")));
            result.add(item);
        }
        return result;
    }

    /** 分类库存结构。 */
    public List<Map<String, Object>> categoryStock() {
        return stockMapper.selectCategoryStock();
    }

    /** 仓库库存分布。 */
    public List<Map<String, Object>> warehouseStock() {
        return stockMapper.selectWarehouseStock();
    }

    /** 待办。 */
    public Map<String, Object> todo() {
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("pendingInbound", count(inboundOrderMapper.selectCount(Wrappers.<InboundOrder>lambdaQuery()
                .eq(InboundOrder::getStatus, 1))));
        res.put("pendingOutbound", count(outboundOrderMapper.selectCount(Wrappers.<OutboundOrder>lambdaQuery()
                .eq(OutboundOrder::getStatus, 1))));
        res.put("adjustPending", count(stockAdjustMapper.selectCount(Wrappers.<StockAdjust>lambdaQuery()
                .in(StockAdjust::getStatus, 0, 1))));
        res.put("transferPending", count(transferOrderMapper.selectCount(Wrappers.<TransferOrder>lambdaQuery()
                .in(TransferOrder::getStatus, 0, 1))));
        res.put("checkRunning", count(checkOrderMapper.selectCount(Wrappers.<CheckOrder>lambdaQuery()
                .eq(CheckOrder::getStatus, 1))));
        res.put("freezeActive", count(freezeOrderMapper.selectCount(Wrappers.<FreezeOrder>lambdaQuery()
                .eq(FreezeOrder::getStatus, 1))));
        return res;
    }

    /** 最近库存流水。 */
    public List<Map<String, Object>> recentFlow(Integer limit) {
        int size = (limit == null || limit <= 0) ? 10 : Math.min(limit, 200);
        return stockFlowMapper.selectRecent(size);
    }

    private BigDecimal todayQty(String bizType) {
        Map<String, Object> row = stockFlowMapper.sumTodayByBizType(bizType);
        BigDecimal qty = row == null ? BigDecimal.ZERO : Nums.dec(row.get("qty"));
        return qty.abs();
    }

    private long count(Long value) {
        return value == null ? 0L : value;
    }
}
