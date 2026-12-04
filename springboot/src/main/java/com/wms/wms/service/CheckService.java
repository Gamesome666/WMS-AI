package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.CheckDetailForm;
import com.wms.wms.dto.CheckForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.CheckDetail;
import com.wms.wms.entity.CheckOrder;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.Stock;
import com.wms.wms.mapper.CheckDetailMapper;
import com.wms.wms.mapper.CheckOrderMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.StockMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 库存盘点服务：1盘点中 → 2已完成 / 3已作废。 */
@Service
@RequiredArgsConstructor
public class CheckService {

    private final CheckOrderMapper orderMapper;
    private final CheckDetailMapper detailMapper;
    private final StockMapper stockMapper;
    private final LocationMapper locationMapper;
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
            throw BizException.of("盘点单不存在");
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("order", order);
        res.put("details", detailMapper.selectDetailList(id));
        return res;
    }

    /** 创建盘点单：按当前库存快照生成明细，status=1。 */
    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(CheckForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("盘点仓库不能为空");
        }
        List<Long> locationIds = form.getLocationIds();
        List<Stock> stocks = stockMapper.selectList(Wrappers.<Stock>lambdaQuery()
                .eq(Stock::getWarehouseId, form.getWarehouseId())
                .in(locationIds != null && !locationIds.isEmpty(), Stock::getLocationId, locationIds)
                .gt(Stock::getQuantity, BigDecimal.ZERO)
                .orderByAsc(Stock::getLocationId)
                .orderByAsc(Stock::getId));
        if (stocks.isEmpty()) {
            throw BizException.of("所选范围内没有库存记录，无法生成盘点单");
        }

        CheckOrder order = new CheckOrder();
        order.setOrderNo(orderNoService.next(OrderNoService.CHECK));
        order.setWarehouseId(form.getWarehouseId());
        order.setCheckType(StringUtils.hasText(form.getCheckType()) ? form.getCheckType() : "partial");
        order.setStatus(1);
        order.setTotalItems(stocks.size());
        order.setDiffItems(0);
        order.setCreator(UserContext.username());
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setRemark(form.getRemark());
        order.setDelFlag(0);
        orderMapper.insert(order);

        for (Stock s : stocks) {
            CheckDetail d = new CheckDetail();
            d.setCheckId(order.getId());
            d.setLocationId(s.getLocationId());
            d.setGoodsId(s.getGoodsId());
            d.setBatchNo(s.getBatchNo());
            d.setBookQty(Nums.nz(s.getQuantity()));
            detailMapper.insert(d);
        }

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        res.put("totalItems", order.getTotalItems());
        return res;
    }

    /** 批量保存实盘数与差异（diffQty = actualQty - bookQty）。 */
    @Transactional(rollbackFor = Exception.class)
    public void saveDetails(Long id, List<CheckDetailForm> forms) {
        CheckOrder order = requireEntity(id);
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("仅盘点中状态可录入实盘数量");
        }
        if (forms == null || forms.isEmpty()) {
            return;
        }
        for (CheckDetailForm f : forms) {
            if (f.getId() == null) {
                throw BizException.of("盘点明细ID不能为空");
            }
            CheckDetail detail = detailMapper.selectById(f.getId());
            if (detail == null || !id.equals(detail.getCheckId())) {
                throw BizException.of("盘点明细不存在或不属于该盘点单");
            }
            if (f.getActualQty() == null) {
                detail.setActualQty(null);
                detail.setDiffQty(null);
            } else {
                if (f.getActualQty().compareTo(BigDecimal.ZERO) < 0) {
                    throw BizException.of("实盘数量不能为负数");
                }
                detail.setActualQty(f.getActualQty());
                detail.setDiffQty(f.getActualQty().subtract(Nums.nz(detail.getBookQty())));
            }
            if (f.getRemark() != null) {
                detail.setRemark(f.getRemark());
            }
            detailMapper.updateById(detail);
        }
    }

    /** 完成盘点：按差异写入库存与流水（biz_type='check'），status=2。 */
    @Transactional(rollbackFor = Exception.class)
    public void finish(Long id) {
        CheckOrder order = requireEntity(id);
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("单据状态不允许完成盘点");
        }
        List<CheckDetail> details = detailMapper.selectList(Wrappers.<CheckDetail>lambdaQuery()
                .eq(CheckDetail::getCheckId, id)
                .orderByAsc(CheckDetail::getId));
        if (details.isEmpty()) {
            throw BizException.of("盘点单没有明细");
        }
        String operator = UserContext.username();
        int diffItems = 0;
        for (CheckDetail d : details) {
            BigDecimal diff = d.getDiffQty();
            if (diff == null || diff.compareTo(BigDecimal.ZERO) == 0) {
                continue;
            }
            diffItems++;
            Location loc = locationMapper.selectById(d.getLocationId());
            if (loc == null) {
                throw BizException.of("盘点库位不存在，无法写入库存");
            }
            if (diff.compareTo(BigDecimal.ZERO) > 0) {
                stockService.stockIn(order.getWarehouseId(), loc.getAreaId(), d.getLocationId(), d.getGoodsId(),
                        d.getBatchNo(), diff, null, null, operator, "check", order.getOrderNo());
            } else {
                stockService.stockOut(order.getWarehouseId(), loc.getAreaId(), d.getLocationId(), d.getGoodsId(),
                        d.getBatchNo(), diff.negate(), operator, "check", order.getOrderNo());
            }
        }
        order.setStatus(2);
        order.setDiffItems(diffItems);
        order.setTotalItems(details.size());
        order.setChecker(operator);
        order.setCheckTime(LocalDateTime.now());
        orderMapper.updateById(order);
    }

    /** 作废：1 → 3 */
    @Transactional(rollbackFor = Exception.class)
    public void voidOrder(Long id) {
        CheckOrder order = requireEntity(id);
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("当前单据状态不允许作废");
        }
        order.setStatus(3);
        orderMapper.updateById(order);
    }

    private CheckOrder requireEntity(Long id) {
        CheckOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("盘点单不存在");
        }
        return order;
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
