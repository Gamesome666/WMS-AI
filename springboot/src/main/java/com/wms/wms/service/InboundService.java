package com.wms.wms.service;

import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.security.UserContext;
import com.wms.wms.dto.InboundDetailForm;
import com.wms.wms.dto.InboundForm;
import com.wms.wms.dto.OrderQuery;
import com.wms.wms.entity.Goods;
import com.wms.wms.entity.InboundDetail;
import com.wms.wms.entity.InboundOrder;
import com.wms.wms.entity.Location;
import com.wms.wms.mapper.GoodsMapper;
import com.wms.wms.mapper.InboundDetailMapper;
import com.wms.wms.mapper.InboundOrderMapper;
import com.wms.wms.mapper.LocationMapper;
import com.wms.wms.support.Nums;
import com.wms.wms.support.Pages;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 入库单服务：0草稿 → 1待审核 → 2已入库 / 3已作废。 */
@Service
@RequiredArgsConstructor
public class InboundService {

    private final InboundOrderMapper orderMapper;
    private final InboundDetailMapper detailMapper;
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
            throw BizException.of("入库单不存在");
        }
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("order", order);
        res.put("details", detailMapper.selectDetailList(id));
        return res;
    }

    @Transactional(rollbackFor = Exception.class)
    public Map<String, Object> create(InboundForm form) {
        if (form.getWarehouseId() == null) {
            throw BizException.of("入库仓库不能为空");
        }
        List<InboundDetail> details = buildDetails(form);

        InboundOrder order = new InboundOrder();
        order.setOrderNo(orderNoService.next(OrderNoService.INBOUND));
        order.setWarehouseId(form.getWarehouseId());
        order.setSupplierId(form.getSupplierId());
        order.setOrderType(StringUtils.hasText(form.getOrderType()) ? form.getOrderType() : "purchase");
        order.setStatus(0);
        order.setSource(StringUtils.hasText(form.getSource()) ? form.getSource() : "manual");
        order.setRemark(form.getRemark());
        order.setCreator(UserContext.username());
        order.setCreatorId(UserContext.get() == null ? null : UserContext.get().getUserId());
        order.setTotalQty(totalQty(details));
        order.setTotalAmount(totalAmount(details));
        order.setDelFlag(0);
        orderMapper.insert(order);

        for (InboundDetail d : details) {
            d.setOrderId(order.getId());
            detailMapper.insert(d);
        }

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("id", order.getId());
        res.put("orderNo", order.getOrderNo());
        return res;
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Long id, InboundForm form) {
        InboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可修改");
        }
        if (form.getWarehouseId() == null) {
            throw BizException.of("入库仓库不能为空");
        }
        List<InboundDetail> details = buildDetails(form);

        order.setWarehouseId(form.getWarehouseId());
        order.setSupplierId(form.getSupplierId());
        order.setOrderType(StringUtils.hasText(form.getOrderType()) ? form.getOrderType() : "purchase");
        if (StringUtils.hasText(form.getSource())) {
            order.setSource(form.getSource());
        }
        order.setRemark(form.getRemark());
        order.setTotalQty(totalQty(details));
        order.setTotalAmount(totalAmount(details));
        orderMapper.updateById(order);

        detailMapper.delete(Wrappers.<InboundDetail>lambdaQuery().eq(InboundDetail::getOrderId, id));
        for (InboundDetail d : details) {
            d.setId(null);
            d.setOrderId(id);
            detailMapper.insert(d);
        }
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        InboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可删除");
        }
        detailMapper.delete(Wrappers.<InboundDetail>lambdaQuery().eq(InboundDetail::getOrderId, id));
        orderMapper.deleteById(id);
    }

    /** 草稿 → 待审核 */
    @Transactional(rollbackFor = Exception.class)
    public void submit(Long id) {
        InboundOrder order = requireEntity(id);
        if (!Integer.valueOf(0).equals(order.getStatus())) {
            throw BizException.of("仅草稿状态可提交审核");
        }
        List<InboundDetail> details = detailList(id);
        if (details.isEmpty()) {
            throw BizException.of("入库单没有明细，无法提交");
        }
        order.setStatus(1);
        orderMapper.updateById(order);
    }

    /** 待审核 → 已入库：逐行写入库存与流水。 */
    @Transactional(rollbackFor = Exception.class)
    public void audit(Long id) {
        InboundOrder order = requireEntity(id);
        if (!Integer.valueOf(1).equals(order.getStatus())) {
            throw BizException.of("单据状态不允许审核");
        }
        List<InboundDetail> details = detailList(id);
        if (details.isEmpty()) {
            throw BizException.of("入库单没有明细，无法审核");
        }
        String operator = UserContext.username();
        for (InboundDetail d : details) {
            Location loc = locationMapper.selectById(d.getLocationId());
            if (loc == null) {
                throw BizException.of("库位不存在，无法入库");
            }
            stockService.stockIn(order.getWarehouseId(), loc.getAreaId(), d.getLocationId(), d.getGoodsId(),
                    d.getBatchNo(), d.getQuantity(), d.getProductionDate(), d.getExpiryDate(),
                    operator, "in", order.getOrderNo());
        }
        LocalDateTime now = LocalDateTime.now();
        order.setStatus(2);
        order.setAuditor(operator);
        order.setAuditTime(now);
        order.setInboundTime(now);
        orderMapper.updateById(order);
    }

    /** 作废：0/1 → 3 */
    @Transactional(rollbackFor = Exception.class)
    public void voidOrder(Long id) {
        InboundOrder order = requireEntity(id);
        Integer status = order.getStatus();
        if (!Integer.valueOf(0).equals(status) && !Integer.valueOf(1).equals(status)) {
            throw BizException.of("当前单据状态不允许作废");
        }
        order.setStatus(3);
        orderMapper.updateById(order);
    }

    private InboundOrder requireEntity(Long id) {
        InboundOrder order = orderMapper.selectById(id);
        if (order == null) {
            throw BizException.of("入库单不存在");
        }
        return order;
    }

    private List<InboundDetail> detailList(Long orderId) {
        return detailMapper.selectList(Wrappers.<InboundDetail>lambdaQuery()
                .eq(InboundDetail::getOrderId, orderId)
                .orderByAsc(InboundDetail::getId));
    }

    /** 明细校验 + 装配（批次号必填、到期日自动推算、金额后端计算）。 */
    private List<InboundDetail> buildDetails(InboundForm form) {
        List<InboundDetailForm> forms = form.getDetails();
        if (forms == null || forms.isEmpty()) {
            throw BizException.of("入库明细不能为空");
        }
        List<InboundDetail> list = new ArrayList<>();
        for (int i = 0; i < forms.size(); i++) {
            InboundDetailForm f = forms.get(i);
            int no = i + 1;
            if (f.getGoodsId() == null) {
                throw BizException.of("第 %d 行商品不能为空", no);
            }
            if (f.getLocationId() == null) {
                throw BizException.of("第 %d 行库位不能为空", no);
            }
            if (f.getQuantity() == null || f.getQuantity().compareTo(BigDecimal.ZERO) <= 0) {
                throw BizException.of("第 %d 行入库数量必须大于 0", no);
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

            LocalDate productionDate = f.getProductionDate();
            LocalDate expiryDate = f.getExpiryDate();
            int shelfLife = goods.getShelfLifeDays() == null ? 0 : goods.getShelfLifeDays();
            if (expiryDate == null && shelfLife > 0 && productionDate != null) {
                expiryDate = productionDate.plusDays(shelfLife);
            }

            InboundDetail d = new InboundDetail();
            d.setGoodsId(f.getGoodsId());
            d.setLocationId(f.getLocationId());
            d.setBatchNo(f.getBatchNo());
            d.setQuantity(f.getQuantity());
            d.setPrice(price);
            d.setAmount(f.getQuantity().multiply(price).setScale(2, RoundingMode.HALF_UP));
            d.setProductionDate(productionDate);
            d.setExpiryDate(expiryDate);
            d.setRemark(f.getRemark());
            list.add(d);
        }
        return list;
    }

    private BigDecimal totalQty(List<InboundDetail> details) {
        BigDecimal total = BigDecimal.ZERO;
        for (InboundDetail d : details) {
            total = total.add(Nums.nz(d.getQuantity()));
        }
        return total;
    }

    private BigDecimal totalAmount(List<InboundDetail> details) {
        BigDecimal total = BigDecimal.ZERO;
        for (InboundDetail d : details) {
            total = total.add(Nums.nz(d.getAmount()));
        }
        return total;
    }

    /** 只传日期时补全到当天末尾，便于 create_time 比较。 */
    private void normalizeTime(OrderQuery q) {
        if (StringUtils.hasText(q.getEndTime()) && q.getEndTime().length() == 10) {
            q.setEndTime(q.getEndTime() + " 23:59:59");
        }
        if (StringUtils.hasText(q.getBeginTime()) && q.getBeginTime().length() == 10) {
            q.setBeginTime(q.getBeginTime() + " 00:00:00");
        }
    }
}
