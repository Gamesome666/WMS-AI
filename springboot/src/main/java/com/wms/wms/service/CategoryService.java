package com.wms.wms.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.BizException;
import com.wms.common.PageResult;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Category;
import com.wms.wms.entity.Goods;
import com.wms.wms.mapper.CategoryMapper;
import com.wms.wms.mapper.GoodsMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 商品分类服务。 */
@Service
@RequiredArgsConstructor
public class CategoryService {

    private final CategoryMapper categoryMapper;
    private final GoodsMapper goodsMapper;

    public PageResult<Category> page(MasterQuery q) {
        Page<Category> page = new Page<>(q.safePageNum(), q.safePageSize());
        String kw = q.getKeyword();
        return PageResult.of(categoryMapper.selectPage(page, Wrappers.<Category>lambdaQuery()
                .and(StringUtils.hasText(kw), w -> w
                        .like(Category::getCategoryCode, kw).or()
                        .like(Category::getCategoryName, kw))
                .eq(q.getStatus() != null, Category::getStatus, q.getStatus())
                .orderByAsc(Category::getOrderNum)
                .orderByAsc(Category::getId)));
    }

    public List<Category> list() {
        return categoryMapper.selectList(Wrappers.<Category>lambdaQuery()
                .orderByAsc(Category::getOrderNum)
                .orderByAsc(Category::getId));
    }

    /** 分类树：[{id, categoryCode, categoryName, label, parentId, children}] */
    public List<Map<String, Object>> tree() {
        List<Category> all = list();
        Map<Long, Map<String, Object>> nodes = new LinkedHashMap<>();
        for (Category c : all) {
            Map<String, Object> node = new LinkedHashMap<>();
            node.put("id", c.getId());
            node.put("categoryCode", c.getCategoryCode());
            node.put("categoryName", c.getCategoryName());
            node.put("label", c.getCategoryName());
            node.put("parentId", c.getParentId());
            node.put("status", c.getStatus());
            node.put("children", new ArrayList<Map<String, Object>>());
            nodes.put(c.getId(), node);
        }
        List<Map<String, Object>> roots = new ArrayList<>();
        for (Category c : all) {
            Map<String, Object> node = nodes.get(c.getId());
            Long parentId = c.getParentId();
            Map<String, Object> parent = parentId == null ? null : nodes.get(parentId);
            if (parent == null) {
                roots.add(node);
            } else {
                @SuppressWarnings("unchecked")
                List<Map<String, Object>> children = (List<Map<String, Object>>) parent.get("children");
                children.add(node);
            }
        }
        return roots;
    }

    public Category getById(Long id) {
        Category category = categoryMapper.selectById(id);
        if (category == null) {
            throw BizException.of("商品分类不存在");
        }
        return category;
    }

    @Transactional(rollbackFor = Exception.class)
    public Long create(Category category) {
        checkRequired(category);
        category.setId(null);
        if (category.getStatus() == null) {
            category.setStatus(1);
        }
        if (category.getParentId() == null) {
            category.setParentId(0L);
        }
        if (category.getOrderNum() == null) {
            category.setOrderNum(0);
        }
        category.setDelFlag(0);
        categoryMapper.insert(category);
        return category.getId();
    }

    @Transactional(rollbackFor = Exception.class)
    public void update(Category category) {
        if (category.getId() == null) {
            throw BizException.of("分类ID不能为空");
        }
        getById(category.getId());
        checkRequired(category);
        if (category.getId().equals(category.getParentId())) {
            throw BizException.of("上级分类不能是自己");
        }
        category.setDelFlag(null);
        categoryMapper.updateById(category);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        Category category = getById(id);
        Long childCount = categoryMapper.selectCount(Wrappers.<Category>lambdaQuery()
                .eq(Category::getParentId, id));
        if (childCount != null && childCount > 0) {
            throw BizException.of("分类[%s]下还有 %d 个子分类，请先删除子分类", category.getCategoryName(), childCount);
        }
        Long goodsCount = goodsMapper.selectCount(Wrappers.<Goods>lambdaQuery()
                .eq(Goods::getCategoryId, id));
        if (goodsCount != null && goodsCount > 0) {
            throw BizException.of("分类[%s]下还有 %d 个商品，无法删除", category.getCategoryName(), goodsCount);
        }
        categoryMapper.deleteById(id);
    }

    private void checkRequired(Category category) {
        if (!StringUtils.hasText(category.getCategoryCode())) {
            throw BizException.of("分类编码不能为空");
        }
        if (!StringUtils.hasText(category.getCategoryName())) {
            throw BizException.of("分类名称不能为空");
        }
    }
}
