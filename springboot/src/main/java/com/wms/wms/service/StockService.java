package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.FlowQuery;
import com.wms.wms.dto.StockQuery;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.Stock;
import com.wms.wms.entity.StockFlow;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.StockFlowMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

/**
 * 库存核心服务：所有库存变更（入库/出库/移库/调整/盘点/冻结）都必须走这里，
 * 保证 wms_stock 与 wms_stock_flow 同步、before_qty/after_qty 准确、库存行永不物理删除。
 */
@Service
@RequiredArgsConstructor
public class StockService {

    private static final BigDecimal ZERO = BigDecimal.ZERO;

    private final StockMapper stockMapper;
    private final StockFlowMapper stockFlowMapper;
    private final LocationMapper locationMapper;
    private final GoodsMapper goodsMapper;

    /** 入库：库存行 upsert（不存在则以 0 新建）+ 正数流水。 */
    public void stockIn(Long warehouseId, Long areaId, Long locationId, Long goodsId, String batchNo,
                        BigDecimal qty, LocalDate productionDate, LocalDate expiryDate,
                        String operator, String bizType, String bizNo) {
        if (warehouseId == null || locationId == null || goodsId == null) {
            throw BizException.of("入库参数不完整：仓库/库位/商品不能为空");
        }
        if (qty == null || qty.compareTo(ZERO) <= 0) {
            throw BizException.of("入库数量必须大于 0");
        }
        String batch = normalize(batchNo);
        Long area = areaId == null ? areaIdOf(locationId) : areaId;
        Stock row = find(warehouseId, locationId, goodsId, batch);
        BigDecimal before;
        if (row == null) {
            before = ZERO;
            row = new Stock();
            row.setWarehouseId(warehouseId);
            row.setAreaId(area);
            row.setLocationId(locationId);
            row.setGoodsId(goodsId);
            row.setBatchNo(batch);
            row.setQuantity(qty);
            row.setFrozenQty(ZERO);
            row.setProductionDate(productionDate);
            row.setExpiryDate(expiryDate);
            row.setLastInTime(LocalDateTime.now());
            stockMapper.insert(row);
        } else {
            before = Nums.nz(row.getQuantity());
            row.setQuantity(before.add(qty));
            row.setLastInTime(LocalDateTime.now());
            if (area != null) {
                row.setAreaId(area);
            }
            if (productionDate != null) {
                row.setProductionDate(productionDate);
            }
            if (expiryDate != null) {
                row.setExpiryDate(expiryDate);
            }
            stockMapper.updateById(row);
        }
        writeFlow(bizType, bizNo, warehouseId, locationId, goodsId, batch,
                qty, before, before.add(qty), operator, remarkOf(bizType));
    }

    /** 出库：校验 可用量 = quantity - frozen_qty，扣减 + 负数流水。 */
    public void stockOut(Long warehouseId, Long areaId, Long locationId, Long goodsId, String batchNo,
                         BigDecimal qty, String operator, String bizType, String bizNo) {
        if (warehouseId == null || locationId == null || goodsId == null) {
            throw BizException.of("出库参数不完整：仓库/库位/商品不能为空");
        }
        if (qty == null || qty.compareTo(ZERO) <= 0) {
            throw BizException.of("出库数量必须大于 0");
        }
        String batch = normalize(batchNo);
        Stock row = find(warehouseId, locationId, goodsId, batch);
        BigDecimal quantity = row == null ? ZERO : Nums.nz(row.getQuantity());
        BigDecimal frozen = row == null ? ZERO : Nums.nz(row.getFrozenQty());
        BigDecimal available = quantity.subtract(frozen);
        if (row == null || available.compareTo(qty) < 0) {
            throw BizException.of("库位[%s] 商品[%s] 可用 %s 不足 %s",
                    codeOf(locationId), nameOf(goodsId), Nums.text(available), Nums.text(qty));
        }
        BigDecimal after = quantity.subtract(qty);
        row.setQuantity(after);
        row.setLastOutTime(LocalDateTime.now());
        stockMapper.updateById(row);
        writeFlow(bizType, bizNo, warehouseId, locationId, goodsId, batch,
                qty.negate(), quantity, after, operator, remarkOf(bizType));
    }

    /** 冻结(delta>0) / 解冻(delta<0)：校验不超可用，流水 change_qty=0。 */
    public void changeFrozen(Long warehouseId, Long locationId, Long goodsId, String batchNo, BigDecimal deltaQty,
                             String operator, String bizType, String bizNo) {
        if (warehouseId == null || locationId == null || goodsId == null) {
            throw BizException.of("冻结参数不完整：仓库/库位/商品不能为空");
        }
        if (deltaQty == null || deltaQty.compareTo(ZERO) == 0) {
            throw BizException.of("冻结数量不能为 0");
        }
        String batch = normalize(batchNo);
        Stock row = find(warehouseId, locationId, goodsId, batch);
        BigDecimal quantity = row == null ? ZERO : Nums.nz(row.getQuantity());
        BigDecimal frozen = row == null ? ZERO : Nums.nz(row.getFrozenQty());
        BigDecimal target = frozen.add(deltaQty);
        if (target.compareTo(ZERO) < 0) {
            throw BizException.of("库位[%s] 商品[%s] 已冻结 %s，解冻 %s 超出冻结量",
                    codeOf(locationId), nameOf(goodsId), Nums.text(frozen), Nums.text(deltaQty.abs()));
        }
        if (target.compareTo(quantity) > 0) {
            throw BizException.of("库位[%s] 商品[%s] 可用 %s 不足 %s",
                    codeOf(locationId), nameOf(goodsId),
                    Nums.text(quantity.subtract(frozen)), Nums.text(deltaQty));
        }
        row.setFrozenQty(target);
        stockMapper.updateById(row);
        String remark = (deltaQty.signum() > 0 ? "冻结 " : "解冻 ") + Nums.text(deltaQty.abs());
        writeFlow(bizType, bizNo, warehouseId, locationId, goodsId, batch,
                ZERO, quantity, quantity, operator, remark);
    }

    /** 有库存行时返回可用量（quantity - frozen_qty），无行返回 0。 */
    public BigDecimal availableOf(Long warehouseId, Long locationId, Long goodsId, String batchNo) {
        Stock row = find(warehouseId, locationId, goodsId, normalize(batchNo));
        if (row == null) {
            return ZERO;
        }
        return Nums.nz(row.getQuantity()).subtract(Nums.nz(row.getFrozenQty()));
    }

    /** 当前在库量（无行返回 0）。 */
    public BigDecimal quantityOf(Long warehouseId, Long locationId, Long goodsId, String batchNo) {
        Stock row = find(warehouseId, locationId, goodsId, normalize(batchNo));
        return row == null ? ZERO : Nums.nz(row.getQuantity());
    }

    /** 库位所属库区（库存行创建/校验用）。 */
    public Long areaIdOf(Long locationId) {
        if (locationId == null) {
            return null;
        }
        Location loc = locationMapper.selectById(locationId);
        return loc == null ? null : loc.getAreaId();
    }

    // ==================== 只读查询（/api/wms/stock） ====================

    /** 库存分页：带 warehouseName/areaName/locationCode/goodsCode/goodsName/unit。 */
    public PageResult<Map<String, Object>> page(StockQuery q) {
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = stockMapper.pageStock(page, q);
        return Pages.of(result);
    }

    /** 单条库存（含联表字段）。 */
    public Map<String, Object> detail(Long id) {
        Map<String, Object> stock = stockMapper.selectStockDetail(id);
        if (stock == null) {
            throw BizException.of("库存记录不存在");
        }
        return stock;
    }

    /** 按商品汇总（不分页）。 */
    public List<Map<String, Object>> summary(Long warehouseId) {
        return stockMapper.selectSummary(warehouseId);
    }

    /** 库存流水分页。 */
    public PageResult<Map<String, Object>> flowPage(FlowQuery q) {
        if (StringUtils.hasText(q.getEndTime()) && q.getEndTime().length() == 10) {
            q.setEndTime(q.getEndTime() + " 23:59:59");
        }
        if (StringUtils.hasText(q.getBeginTime()) && q.getBeginTime().length() == 10) {
            q.setBeginTime(q.getBeginTime() + " 00:00:00");
        }
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = stockFlowMapper.pageFlow(page, q);
        return Pages.of(result);
    }

    /** 写库存流水。 */
    private void writeFlow(String bizType, String bizNo, Long warehouseId, Long locationId, Long goodsId,
                           String batchNo, BigDecimal changeQty, BigDecimal beforeQty, BigDecimal afterQty,
                           String operator, String remark) {
        StockFlow flow = new StockFlow();
        flow.setBizType(bizType);
        flow.setBizOrderNo(bizNo);
        flow.setWarehouseId(warehouseId);
        flow.setLocationId(locationId);
        flow.setGoodsId(goodsId);
        flow.setBatchNo(batchNo);
        flow.setChangeQty(changeQty);
        flow.setBeforeQty(beforeQty);
        flow.setAfterQty(afterQty);
        flow.setOperator(operator);
        flow.setRemark(remark);
        stockFlowMapper.insert(flow);
    }

    /** 定位库存行（唯一键 warehouse_id + location_id + goods_id + batch_no）。 */
    private Stock find(Long warehouseId, Long locationId, Long goodsId, String batchNo) {
        return stockMapper.selectOne(Wrappers.<Stock>lambdaQuery()
                .eq(Stock::getWarehouseId, warehouseId)
                .eq(Stock::getLocationId, locationId)
                .eq(Stock::getGoodsId, goodsId)
                .eq(Stock::getBatchNo, batchNo)
                .last("LIMIT 1"));
    }

    private String normalize(String batchNo) {
        return batchNo == null ? "" : batchNo.trim();
    }

    private String codeOf(Long locationId) {
        Location loc = locationId == null ? null : locationMapper.selectById(locationId);
        return loc == null ? ("#" + locationId) : loc.getLocationCode();
    }

    private String nameOf(Long goodsId) {
        Goods goods = goodsId == null ? null : goodsMapper.selectById(goodsId);
        return goods == null ? ("#" + goodsId) : goods.getGoodsName();
    }

    private String remarkOf(String bizType) {
        if (bizType == null) {
            return null;
        }
        return switch (bizType) {
            case "in" -> "入库";
            case "out" -> "出库";
            case "transfer" -> "移库";
            case "adjust" -> "库存调整";
            case "check" -> "盘点差异";
            case "freeze" -> "冻结";
            case "unfreeze" -> "解冻";
            default -> null;
        };
    }
}
