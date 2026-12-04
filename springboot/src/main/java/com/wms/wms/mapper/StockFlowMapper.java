package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.FlowQuery;
import com.wms.wms.entity.StockFlow;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;

/** 库存流水 */
@Mapper
public interface StockFlowMapper extends BaseMapper<StockFlow> {

    String BASE = """
            SELECT f.id AS id,
                   f.biz_type AS bizType,
                   f.biz_order_no AS bizOrderNo,
                   f.warehouse_id AS warehouseId,
                   f.location_id AS locationId,
                   f.goods_id AS goodsId,
                   f.batch_no AS batchNo,
                   f.change_qty AS changeQty,
                   f.before_qty AS beforeQty,
                   f.after_qty AS afterQty,
                   f.operator AS operator,
                   f.remark AS remark,
                   DATE_FORMAT(f.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   w.warehouse_name AS warehouseName,
                   l.location_code AS locationCode,
                   g.goods_code AS goodsCode,
                   g.goods_name AS goodsName,
                   g.unit AS unit
            FROM wms_stock_flow f
            LEFT JOIN wms_warehouse w ON w.id = f.warehouse_id
            LEFT JOIN wms_location l ON l.id = f.location_id
            LEFT JOIN wms_goods g ON g.id = f.goods_id
            """;

    /** 流水分页。 */
    @Select("<script>" + BASE + """
            <where>
                <if test="q.goodsId != null">AND f.goods_id = #{q.goodsId}</if>
                <if test="q.bizType != null and q.bizType != ''">AND f.biz_type = #{q.bizType}</if>
                <if test="q.warehouseId != null">AND f.warehouse_id = #{q.warehouseId}</if>
                <if test="q.beginTime != null and q.beginTime != ''">AND f.create_time &gt;= #{q.beginTime}</if>
                <if test="q.endTime != null and q.endTime != ''">AND f.create_time &lt;= #{q.endTime}</if>
            </where>
            ORDER BY f.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageFlow(Page<Map<String, Object>> page, @Param("q") FlowQuery q);

    /** 今日某业务类型的数量合计（change_qty 之和，出库为负）。 */
    @Select("""
            SELECT IFNULL(SUM(change_qty), 0) AS qty
            FROM wms_stock_flow
            WHERE biz_type = #{bizType} AND DATE(create_time) = CURDATE()
            """)
    Map<String, Object> sumTodayByBizType(@Param("bizType") String bizType);

    /** 近 N 天出入库趋势（按天聚合）。 */
    @Select("""
            SELECT DATE_FORMAT(f.create_time, '%Y-%m-%d') AS d,
                   IFNULL(SUM(IF(f.biz_type = 'in', f.change_qty, 0)), 0) AS inboundQty,
                   IFNULL(SUM(IF(f.biz_type = 'out', -f.change_qty, 0)), 0) AS outboundQty,
                   IFNULL(SUM(IF(f.biz_type = 'in', f.change_qty * IFNULL(g.purchase_price, 0), 0)), 0) AS inboundAmount,
                   IFNULL(SUM(IF(f.biz_type = 'out', -f.change_qty * IFNULL(g.purchase_price, 0), 0)), 0) AS outboundAmount
            FROM wms_stock_flow f
            LEFT JOIN wms_goods g ON g.id = f.goods_id
            WHERE f.create_time >= #{startDate}
            GROUP BY d
            ORDER BY d
            """)
    List<Map<String, Object>> selectTrend(@Param("startDate") LocalDate startDate);

    /** 最近流水。 */
    @Select(BASE + "ORDER BY f.id DESC LIMIT #{limit}")
    List<Map<String, Object>> selectRecent(@Param("limit") Integer limit);
}
