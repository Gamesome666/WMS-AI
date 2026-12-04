package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Goods;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

/** 商品档案 */
@Mapper
public interface GoodsMapper extends BaseMapper<Goods> {

    /** 分页联表：带 categoryName。 */
    @Select("""
            <script>
            SELECT g.id AS id,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.category_id AS categoryId,
                   g.spec AS spec,
                   g.unit AS unit,
                   g.barcode AS barcode,
                   g.brand AS brand,
                   g.safety_stock_min AS safetyStockMin,
                   g.safety_stock_max AS safetyStockMax,
                   g.shelf_life_days AS shelfLifeDays,
                   g.batch_managed AS batchManaged,
                   g.purchase_price AS purchasePrice,
                   g.sale_price AS salePrice,
                   g.image AS image,
                   g.status AS status,
                   g.remark AS remark,
                   DATE_FORMAT(g.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(g.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   c.category_name AS categoryName
            FROM wms_goods g
            LEFT JOIN wms_category c ON c.id = g.category_id
            <where>
                g.del_flag = 0
                <if test="q.categoryId != null">AND g.category_id = #{q.categoryId}</if>
                <if test="q.status != null">AND g.status = #{q.status}</if>
                <if test="q.keyword != null and q.keyword != ''">
                    AND (g.goods_code LIKE CONCAT('%', #{q.keyword}, '%')
                         OR g.goods_name LIKE CONCAT('%', #{q.keyword}, '%')
                         OR g.barcode LIKE CONCAT('%', #{q.keyword}, '%'))
                </if>
            </where>
            ORDER BY g.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageWithCategory(Page<Map<String, Object>> page, @Param("q") MasterQuery q);

    /** 低库存预警：SUM(quantity) < safety_stock_min。 */
    @Select("""
            <script>
            SELECT g.id AS goodsId,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   IFNULL(SUM(s.quantity), 0) AS totalQty,
                   IFNULL(SUM(s.quantity - s.frozen_qty), 0) AS availableQty,
                   g.safety_stock_min AS safetyStockMin,
                   GREATEST(g.safety_stock_min - IFNULL(SUM(s.quantity), 0), 0) AS gap,
                   #{supplierName} AS supplierName,
                   GREATEST(g.safety_stock_max - IFNULL(SUM(s.quantity - s.frozen_qty), 0), 0) AS suggestionQty
            FROM wms_goods g
            LEFT JOIN wms_stock s ON s.goods_id = g.id
            <if test="warehouseId != null"> AND s.warehouse_id = #{warehouseId}</if>
            WHERE g.status = 1 AND g.del_flag = 0
            GROUP BY g.id, g.goods_code, g.goods_name, g.unit, g.safety_stock_min, g.safety_stock_max
            HAVING IFNULL(SUM(s.quantity), 0) &lt; g.safety_stock_min
            ORDER BY gap DESC
            </script>
            """)
    List<Map<String, Object>> selectLowStock(@Param("warehouseId") Long warehouseId,
                                            @Param("supplierName") String supplierName);

    /** 超储预警：SUM(quantity) > safety_stock_max 且 safety_stock_max > 0。 */
    @Select("""
            <script>
            SELECT g.id AS goodsId,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   IFNULL(SUM(s.quantity), 0) AS totalQty,
                   IFNULL(SUM(s.quantity - s.frozen_qty), 0) AS availableQty,
                   g.safety_stock_min AS safetyStockMin,
                   g.safety_stock_max AS safetyStockMax,
                   GREATEST(IFNULL(SUM(s.quantity), 0) - g.safety_stock_max, 0) AS excess,
                   #{supplierName} AS supplierName
            FROM wms_goods g
            LEFT JOIN wms_stock s ON s.goods_id = g.id
            <if test="warehouseId != null"> AND s.warehouse_id = #{warehouseId}</if>
            WHERE g.status = 1 AND g.del_flag = 0
            GROUP BY g.id, g.goods_code, g.goods_name, g.unit, g.safety_stock_min, g.safety_stock_max
            HAVING IFNULL(SUM(s.quantity), 0) &gt; g.safety_stock_max AND g.safety_stock_max &gt; 0
            ORDER BY excess DESC
            </script>
            """)
    List<Map<String, Object>> selectOverStock(@Param("warehouseId") Long warehouseId,
                                             @Param("supplierName") String supplierName);
}
