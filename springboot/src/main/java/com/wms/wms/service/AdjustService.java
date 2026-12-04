package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.AdjustForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.StockAdjust;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.StockAdjustMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/** 库存调整服务：0草稿 → 2已调整 / 3已作废。 */
@Service
@RequiredArgsConstructor
public class AdjustService {

    private static final String PROFIT = "profit";
    private static final String LOSS = "loss";

    private final StockAdjustMapper orderMapper;
    private final LocationMapper locationMapper;
    private final GoodsMapper goodsMapper;
    private final OrderNoService orderNoService;
    private final StockService stockService;

    public PageResult<Map<String, Object>> page(OrderQuery q) {
        normalizeTime(q);
        Page<Map<String, Object>> page = new Page<>(q.safePageNum(), q.safePageSize());
        IPage<Map<String, Object>> result = orderMapper.pageOrder(page, q);
        return Pages.of(result);
    }

    public Map<String, Object> detail(Long id) {
        Map<String, Object> order = orderMapper.selectOrderDetail(id);
        if (order == null) {
            throw BizException.of("库存调整单不存在");
        }
        return order;
    }

    /** 新建草稿，beforeQty 取当前库存快照。 */
    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(AdjustForm form) {
        validate(form);
        BigDecimal beforeQty = stockService.quantityOf(form.getWarehouseId(), form.getLocationId(),
                form.getGoodsId(), form.getBatchNo());

        StockAdjust order = new StockAdjust();
        order.setOrderNo(orderNoService.next(OrderNoService.ADJUST));
        order.setWarehouseId(form.getWarehouseId());
        order.setLocationId(form.getLocationId());
        order.setGoodsId(form.getGoodsId());
        order.setBatchNo(form.getBatchNo());
        order.setAdjustType(form.getAdjustType());
        order.setBeforeQty(beforeQty);
        order.setAdjustQty(form.getAdjustQty());
        order.setAfterQty(PROFIT.equals(form.getAdjustType())
                ? beforeQty.add(form.getAdjustQty())
                : beforeQty.subtract(form.getAdjustQty()));
        order.setReason(form.getReason());
        order.setStatus(0);
        order.setCreator(UserContext.username());
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setDelFlag(0);
        orderMapper.insert(order);

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        return res;
    }

    /** 审核：盘盈 +adjustQty / 盘亏 -adjustQty，写 biz_type='adjust' 流水。 */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        StockAdjust order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("单据状态不允许审核");
        }
        Location loc = locationMapper.selectById(order.getLocationId());
        if (loc == null) {
            throw BizException.of("调整库位不存在");
        }
        String operator = UserContext.username();
        BigDecimal qty = Nums.nz(order.getAdjustQty());
        if (qty.compareTo(BigDecimal.ZERO) <= 0) {
            throw BizException.of("调整数量必须大于 0");
        }
        if (PROFIT.equals(order.getAdjustType())) {
            stockService.stockIn(order.getWarehouseId(), loc.getAreaId(), order.getLocationId(), order.getGoodsId(),
                    order.getBatchNo(), qty, null, null, operator, "adjust", order.getOrderNo());
        } else {
            stockService.stockOut(order.getWarehouseId(), loc.getAreaId(), order.getLocationId(), order.getGoodsId(),
                    order.getBatchNo(), qty, operator, "adjust", order.getOrderNo());
        }
        BigDecimal afterQty = PROFIT.equals(order.getAdjustType())
                ? Nums.nz(order.getBeforeQty()).add(qty)
                : Nums.nz(order.getBeforeQty()).subtract(qty);
        if (afterQty.compareTo(BigDecimal.ZERO) < 0) {
            throw BizException.of("盘亏数量 %s 大于账面库存 %s，库存不能为负数",
                    Nums.text(qty), Nums.text(order.getBeforeQty()));
        }
        order.setAfterQty(afterQty);
        order.setStatus(2);
        order.setAuditor(operator);
        order.setAuditTime(LocalDateTime.now());
        orderMapper.updateById(order);
    }

    /** 作废：0 → 3 */
    @Transactional(rollbackFor = Exception.class)
    public void voidOrder(Long id) {
        StockAdjust order = requireEntity(id);
        Integer status = order.getStatus();
        if (!Integer.valueOf(0).equals(status) && !Integer.valueOf(1).equals(status)) {
            throw BizException.of("当前单据状态不允许作废");
        }
        order.setStatus(3);
        orderMapper.updateById(order);
    }

    private StockAdjust requireEntity(Long id) {
        StockAdjust order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("库存调整单不存在");
        }
        return order;
    }

    private void validate(AdjustForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("调整仓库不能为空");
        }
        if (form.getLocationId() == null) {
            throw BizException.of("调整库位不能为空");
        }
        if (form.getGoodsId() == null) {
            throw BizException.of("调整商品不能为空");
        }
        if (!PROFIT.equals(form.getAdjustType()) && !LOSS.equals(form.getAdjustType())) {
            throw BizException.of("调整类型只能是 profit(盘盈) 或 loss(盘亏)");
        }
        if (form.getAdjustQty() == null || form.getAdjustQty().compareTo(BigDecimal.ZERO) <= 0) {
            throw BizException.of("调整数量必须大于 0");
        }
        Location loc = locationMapper.selectById(form.getLocationId());
        if (loc == null) {
            throw BizException.of("调整库位不存在");
        }
        if (!form.getWarehouseId().equals(loc.getWarehouseId())) {
            throw BizException.of("库位[%s]不属于所选仓库", loc.getLocationCode());
        }
        Goods goods = goodsMapper.selectById(form.getGoodsId());
        if (goods == null) {
            throw BizException.of("调整商品不存在");
        }
        if (Integer.valueOf(1).equals(goods.getBatchManaged()) && !StringUtils.hasText(form.getBatchNo())) {
            throw BizException.of("商品[%s]为批次管理商品，必须填写批次号", goods.getGoodsName());
        }
    }

    private void normalizeTime(OrderQuery q) {
        if (StringUtils.hasText(q.getEndTime()) && q.getEndTime().length() == 10) {
            q.setEndTime(q.getEndTime() + " 23:59:59");
        }
        if (StringUtils.hasText(q.getBeginTime()) && q.getBeginTime().length() == 10) {
            q.setBeginTime(q.getBeginTime() + " 00:00:00");
        }
    }
}
