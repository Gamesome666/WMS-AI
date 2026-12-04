package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.StockQuery;
import com.wms.wms.entity.Stock;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.Map;

/** 实时库存 */
@Mapper
public interface StockMapper extends BaseMapper<Stock> {

    String BASE = """
            SELECT s.id AS id,
                   s.warehouse_id AS warehouseId,
                   s.area_id AS areaId,
                   s.location_id AS locationId,
                   s.goods_id AS goodsId,
                   s.batch_no AS batchNo,
                   s.quantity AS quantity,
                   s.frozen_qty AS frozenQty,
                   (s.quantity - s.frozen_qty) AS availableQty,
                   DATE_FORMAT(s.production_date, '%Y-%m-%d') AS productionDate,
                   DATE_FORMAT(s.expiry_date, '%Y-%m-%d') AS expiryDate,
                   DATE_FORMAT(s.last_in_time, '%Y-%m-%d %H:%i:%s') AS lastInTime,
                   DATE_FORMAT(s.last_out_time, '%Y-%m-%d %H:%i:%s') AS lastOutTime,
                   DATE_FORMAT(s.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(s.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName,
                   a.area_name AS areaName,
                   l.location_code AS locationCode,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit
            FROM wms_stock s
            LEFT JOIN wms_warehouse w ON w.id = s.warehouse_id
            LEFT JOIN wms_area a ON a.id = s.area_id
            LEFT JOIN wms_location l ON l.id = s.location_id
            LEFT JOIN wms_goods g ON g.id = s.goods_id
            """;

    /** 库存分页（带联表展示字段）。 */
    @Select("<script>" + BASE + """
            <where>
                <if test="q.warehouseId != null">AND s.warehouse_id = #{q.warehouseId}</if>
                <if test="q.areaId != null">AND s.area_id = #{q.areaId}</if>
                <if test="q.locationId != null">AND s.location_id = #{q.locationId}</if>
                <if test="q.goodsId != null">AND s.goods_id = #{q.goodsId}</if>
                <if test="q.batchNo != null and q.batchNo != ''">AND s.batch_no LIKE CONCAT('%', #{q.batchNo}, '%')</if>
                <if test="q.expiringDays != null">AND s.expiry_date IS NOT NULL
                    AND s.expiry_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL #{q.expiringDays} DAY)</if>
                <if test="q.keyword != null and q.keyword != ''">
                    AND (l.location_code LIKE CONCAT('%', #{q.keyword}, '%')
                         OR g.goods_code LIKE CONCAT('%', #{q.keyword}, '%')
                         OR g.goods_name LIKE CONCAT('%', #{q.keyword}, '%'))
                </if>
            </where>
            ORDER BY s.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageStock(Page<Map<String, Object>> page, @Param("q") StockQuery q);

    /** 单条库存（含联表字段）。 */
    @Select(BASE + "WHERE s.id = #{id}")
    Map<String, Object> selectStockDetail(@Param("id") Long id);

    /** 按商品汇总：totalQty/frozenQty/availableQty。 */
    @Select("""
            <script>
            SELECT g.id AS goodsId,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   c.category_name AS categoryName,
                   IFNULL(SUM(s.quantity), 0) AS totalQty,
                   IFNULL(SUM(s.frozen_qty), 0) AS frozenQty,
                   IFNULL(SUM(s.quantity - s.frozen_qty), 0) AS availableQty,
                   g.safety_stock_min AS safetyStockMin,
                   g.safety_stock_max AS safetyStockMax
            FROM wms_goods g
            LEFT JOIN wms_category c ON c.id = g.category_id
            LEFT JOIN wms_stock s ON s.goods_id = g.id
            <if test="warehouseId != null"> AND s.warehouse_id = #{warehouseId}</if>
            WHERE g.del_flag = 0 AND g.status = 1
            GROUP BY g.id, g.goods_code, g.goods_name, g.unit, c.category_name,
                     g.safety_stock_min, g.safety_stock_max
            ORDER BY g.goods_code
            </script>
            """)
    List<Map<String, Object>> selectSummary(@Param("warehouseId") Long warehouseId);

    /** 看板合计：在库量 / 冻结量 / 库存金额。 */
    @Select("""
            SELECT IFNULL(SUM(s.quantity), 0) AS qty,
                   IFNULL(SUM(s.frozen_qty), 0) AS frozenQty,
                   IFNULL(SUM(s.quantity * IFNULL(g.purchase_price, 0)), 0) AS amount
            FROM wms_stock s
            LEFT JOIN wms_goods g ON g.id = s.goods_id
            """)
    Map<String, Object> selectTotals();

    /** 临期库存。 */
    @Select("""
            SELECT s.goods_id AS goodsId,
                   s.batch_no AS batchNo,
                   s.quantity AS quantity,
                   DATE_FORMAT(s.expiry_date, '%Y-%m-%d') AS expiryDate,
                   DATEDIFF(s.expiry_date, CURDATE()) AS daysLeft,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit,
                   l.location_code AS locationCode,
                   w.warehouse_name AS warehouseName
            FROM wms_stock s
            LEFT JOIN wms_goods g ON g.id = s.goods_id
            LEFT JOIN wms_location l ON l.id = s.location_id
            LEFT JOIN wms_warehouse w ON w.id = s.warehouse_id
            WHERE s.expiry_date IS NOT NULL
              AND DATEDIFF(s.expiry_date, CURDATE()) BETWEEN 0 AND #{days}
              AND s.quantity > 0
            ORDER BY s.expiry_date, s.id
            """)
    List<Map<String, Object>> selectExpiring(@Param("days") Integer days);

    /** 分类库存结构。 */
    @Select("""
            SELECT IFNULL(c.category_name, '未分类') AS categoryName,
                   IFNULL(SUM(s.quantity), 0) AS qty,
                   IFNULL(SUM(s.quantity * IFNULL(g.purchase_price, 0)), 0) AS amount
            FROM wms_stock s
            LEFT JOIN wms_goods g ON g.id = s.goods_id
            LEFT JOIN wms_category c ON c.id = g.category_id
            GROUP BY c.id, c.category_name
            ORDER BY qty DESC
            """)
    List<Map<String, Object>> selectCategoryStock();

    /** 仓库库存分布。 */
    @Select("""
            SELECT IFNULL(w.warehouse_name, '未知仓库') AS warehouseName,
                   IFNULL(SUM(s.quantity), 0) AS qty,
                   IFNULL(SUM(s.quantity * IFNULL(g.purchase_price, 0)), 0) AS amount
            FROM wms_stock s
            LEFT JOIN wms_warehouse w ON w.id = s.warehouse_id
            LEFT JOIN wms_goods g ON g.id = s.goods_id
            GROUP BY s.warehouse_id, w.warehouse_name
            ORDER BY qty DESC
            """)
    List<Map<String, Object>> selectWarehouseStock();
}
