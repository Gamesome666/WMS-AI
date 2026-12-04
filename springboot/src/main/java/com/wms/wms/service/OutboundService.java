package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.dto.OutboundDetailForm;
import com.wms.wms.dto.OutboundForm;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.Location;
import com.wms.wms.entity.OutboundDetail;
import com.wms.wms.entity.OutboundOrder;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.mapper.OutboundDetailMapper;
import com.wms.wms.mapper.OutboundOrderMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 出库单服务：0草稿 → 1待审核 → 2已出库 / 3已作废。 */
@Service
@RequiredArgsConstructor
public class OutboundService {

    private final OutboundOrderMapper orderMapper;
    private final OutboundDetailMapper detailMapper;
    private final GoodsMapper goodsMapper;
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
            throw BizException.of("出库单不存在");
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("order", order);
        res.put("details", detailMapper.selectDetailList(id));
        return res;
    }

    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(OutboundForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("出库仓库不能为空");
        }
        List<OutboundDetail> details = buildDetails(form);

        OutboundOrder order = new OutboundOrder();
        order.setOrderNo(orderNoService.next(OrderNoService.OUTBOUND));
        order.setWarehouseId(form.getWarehouseId());
        order.setCustomerId(form.getCustomerId());
        order.setOrderType(StringUtils.hasText(form.getOrderType()) ? form.getOrderType() : "sale");
        order.setStatus(0);
        order.setSource(StringUtils.hasText(form.getSource()) ? form.getSource() : "manual");
        order.setRemark(form.getRemark());
        order.setCreator(UserContext.username());
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setTotalQty(totalQty(details));
        order.setTotalAmount(totalAmount(details));
        order.setDelFlag(0);
        orderMapper.insert(order);

        for (OutboundDetail d : details) {
            d.setOrderId(order.getId());
            detailMapper.insert(d);
        }

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        return res;
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Long id, OutboundForm form) {
        OutboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可修改");
        }
        if (form.getWarehouseId() == null) {
            throw BizException.of("出库仓库不能为空");
        }
        List<OutboundDetail> details = buildDetails(form);

        order.setWarehouseId(form.getWarehouseId());
        order.setCustomerId(form.getCustomerId());
        order.setOrderType(StringUtils.hasText(form.getOrderType()) ? form.getOrderType() : "sale");
        if (StringUtils.hasText(form.getSource())) {
            order.setSource(form.getSource());
        }
        order.setRemark(form.getRemark());
        order.setTotalQty(totalQty(details));
        order.setTotalAmount(totalAmount(details));
        orderMapper.updateById(order);

        detailMapper.delete(Wrappers.<OutboundDetail>lambdaQuery().eq(OutboundDetail::getOrderId, id));
        for (OutboundDetail d : details) {
            d.setId(null);
            d.setOrderId(id);
            detailMapper.insert(d);
        }
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        OutboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可删除");
        }
        detailMapper.delete(Wrappers.<OutboundDetail>lambdaQuery().eq(OutboundDetail::getOrderId, id));
        orderMapper.deleteById(id);
    }

    /** 草稿 → 待审核 */
    @Transactional(rollbackFor = Exception.class)
    public void submit(Long id) {
        OutboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可提交审核");
        }
        if (detailList(id).isEmpty()) {
            throw BizException.of("出库单没有明细，无法提交");
        }
        order.setStatus(1);
        orderMapper.updateById(order);
    }

    /** 待审核 → 已出库：逐行校验可用量，任一行不足整单回滚。 */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        OutboundOrder order = requireEntity(id);
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("单据状态不允许审核");
        }
        List<OutboundDetail> details = detailList(id);
        if (details.isEmpty()) {
            throw BizException.of("出库单没有明细，无法审核");
        }
        String operator = UserContext.username();
        for (OutboundDetail d : details) {
            Location loc = locationMapper.selectById(d.getLocationId());
            if (loc == null) {
                throw BizException.of("库位不存在，无法出库");
            }
            stockService.stockOut(order.getWarehouseId(), loc.getAreaId(), d.getLocationId(), d.getGoodsId(),
                    d.getBatchNo(), d.getQuantity(), operator, "out", order.getOrderNo());
        }
        LocalDateTime now = LocalDateTime.now();
        order.setStatus(2);
        order.setAuditor(operator);
        order.setAuditTime(now);
        order.setOutboundTime(now);
        orderMapper.updateById(order);
    }

    /** 作废：0/1 → 3 */
    @Transactional(rollbackFor = Exception.class)
    public void voidOrder(Long id) {
        OutboundOrder order = requireEntity(id);
        Integer status = order.getStatus();
        if (!Integer.valueOf(0).equals(status) && !Integer.valueOf(1).equals(status)) {
            throw BizException.of("当前单据状态不允许作废");
        }
        order.setStatus(3);
        orderMapper.updateById(order);
    }

    private OutboundOrder requireEntity(Long id) {
        OutboundOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("出库单不存在");
        }
        return order;
    }

    private List<OutboundDetail> detailList(Long orderId) {
        return detailMapper.selectList(Wrappers.<OutboundDetail>lambdaQuery()
                .eq(OutboundDetail::getOrderId, orderId)
                .orderByAsc(OutboundDetail::getId));
    }

    private List<OutboundDetail> buildDetails(OutboundForm form) {
        List<OutboundDetailForm> forms = form.getDetails();
        if (forms == null || forms.isEmpty()) {
            throw BizException.of("出库明细不能为空");
        }
        List<OutboundDetail> list = new ArrayList<>();
        for (int i = 0; i < forms.size(); i++) {
            OutboundDetailForm f = forms.get(i);
            int no = i + 1;
            if (f.getGoodsId() == null) {
                throw BizException.of("第 %d 行商品不能为空", no);
            }
            if (f.getLocationId() == null) {
                throw BizException.of("第 %d 行库位不能为空", no);
            }
            if (f.getQuantity() == null || f.getQuantity().compareTo(BigDecimal.ZERO) <= 0) {
                throw BizException.of("第 %d 行出库数量必须大于 0", no);
            }
            BigDecimal price = Nums.nz(f.getPrice());
            if (price.compareTo(BigDecimal.ZERO) < 0) {
                throw BizException.of("第 %d 行单价不能为负数", no);
            }
            Goods goods = goodsMapper.selectById(f.getGoodsId());
            if (goods == null) {
                throw BizException.of("第 %d 行商品不存在", no);
            }
            Location loc = locationMapper.selectById(f.getLocationId());
            if (loc == null) {
                throw BizException.of("第 %d 行库位不存在", no);
            }
            if (!form.getWarehouseId().equals(loc.getWarehouseId())) {
                throw BizException.of("库位[%s]不属于所选仓库", loc.getLocationCode());
            }
            if (Integer.valueOf(1).equals(goods.getBatchManaged()) && !StringUtils.hasText(f.getBatchNo())) {
                throw BizException.of("商品[%s]为批次管理商品，必须填写批次号", goods.getGoodsName());
            }

            OutboundDetail d = new OutboundDetail();
            d.setGoodsId(f.getGoodsId());
            d.setLocationId(f.getLocationId());
            d.setBatchNo(f.getBatchNo());
            d.setQuantity(f.getQuantity());
            d.setPrice(price);
            d.setAmount(f.getQuantity().multiply(price).setScale(2, RoundingMode.HALF_UP));
            d.setRemark(f.getRemark());
            list.add(d);
        }
        return list;
    }

    private BigDecimal totalQty(List<OutboundDetail> details) {
        BigDecimal total = BigDecimal.ZERO;
        for (OutboundDetail d : details) {
            total = total.add(Nums.nz(d.getQuantity()));
        }
        return total;
    }

    private BigDecimal totalAmount(List<OutboundDetail> details) {
        BigDecimal total = BigDecimal.ZERO;
        for (OutboundDetail d : details) {
            total = total.add(Nums.nz(d.getAmount()));
        }
        return total;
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
