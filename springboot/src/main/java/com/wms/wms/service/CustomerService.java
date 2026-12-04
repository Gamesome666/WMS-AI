package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Customer;
import com.wms.wms.entity.OutboundOrder;
import com.wms.wms.mapper.CustomerMapper;
import com.wms.wms.mapper.OutboundOrderMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.List;

/** 客户服务。 */
@Service
@RequiredArgsConstructor
public class CustomerService {

    private final CustomerMapper customerMapper;
    private final OutboundOrderMapper outboundOrderMapper;

    public PageResult<Customer> page(MasterQuery q) {
        Page<Customer> page = new Page<>(q.safePageNum(), q.safePageSize());
        String kw = q.getKeyword();
        return PageResult.of(customerMapper.selectPage(page, Wrappers.<Customer>lambdaQuery()
                .and(StringUtils.hasText(kw), w -> w
                        .like(Customer::getCustomerCode, kw).or()
                        .like(Customer::getCustomerName, kw).or()
                        .like(Customer::getContact, kw))
                .eq(q.getStatus() != null, Customer::getStatus, q.getStatus())
                .orderByAsc(Customer::getCustomerCode)));
    }

    public List<Customer> list() {
        return customerMapper.selectList(Wrappers.<Customer>lambdaQuery()
                .orderByAsc(Customer::getCustomerCode));
    }

    public Customer getById(Long id) {
        Customer customer = customerMapper.selectById(id);
        if (customer == null) {
            throw BizException.of("客户不存在");
        }
        return customer;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Customer customer) {
        checkRequired(customer);
        customer.setId(null);
        if (customer.getStatus() == null) {
            customer.setStatus(1);
        }
        customer.setDelFlag(0);
        customerMapper.insert(customer);
        return customer.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Customer customer) {
        if (customer.getId() == null) {
            throw BizException.of("客户ID不能为空");
        }
        getById(customer.getId());
        checkRequired(customer);
        customer.setDelFlag(null);
        customerMapper.updateById(customer);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Customer customer = getById(id);
        Long orderCount = outboundOrderMapper.selectCount(Wrappers.<OutboundOrder>lambdaQuery()
                .eq(OutboundOrder::getCustomerId, id));
        if (orderCount != null && orderCount > 0) {
            throw BizException.of("客户[%s]已被 %d 张出库单引用，无法删除",
                    customer.getCustomerName(), orderCount);
        }
        customerMapper.deleteById(id);
    }

    private void checkRequired(Customer customer) {
        if (!StringUtils.hasText(customer.getCustomerCode())) {
            throw BizException.of("客户编码不能为空");
        }
        if (!StringUtils.hasText(customer.getCustomerName())) {
            throw BizException.of("客户名称不能为空");
        }
    }
}
