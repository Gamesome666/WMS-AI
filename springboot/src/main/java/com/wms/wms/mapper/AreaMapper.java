package com.wms.wms.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.baomidou.mybatisplus.core.metadata.IPage;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.wms.dto.MasterQuery;
import com.wms.wms.entity.Area;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/** 库区 */
@Mapper
public interface AreaMapper extends BaseMapper<Area> {

    /** 分页联表：带 warehouseName。 */
    @Select("""
            <script>
            SELECT a.id AS id,
                   a.warehouse_id AS warehouseId,
                   a.area_code AS areaCode,
                   a.area_name AS areaName,
                   a.area_type AS areaType,
                   a.temperature AS temperature,
                   a.status AS status,
                   a.remark AS remark,
                   DATE_FORMAT(a.create_time, '%Y-%m-%d %H:%i:%s') AS createTime,
                   DATE_FORMAT(a.update_time, '%Y-%m-%d %H:%i:%s') AS updateTime,
                   w.warehouse_name AS warehouseName
            FROM wms_area a
            LEFT JOIN wms_warehouse w ON w.id = a.warehouse_id
            <where>
                a.del_flag = 0
                <if test="q.warehouseId != null">AND a.warehouse_id = #{q.warehouseId}</if>
                <if test="q.areaType != null and q.areaType != ''">AND a.area_type = #{q.areaType}</if>
                <if test="q.status != null">AND a.status = #{q.status}</if>
                <if test="q.keyword != null and q.keyword != ''">
                    AND (a.area_code LIKE CONCAT('%', #{q.keyword}, '%')
                         OR a.area_name LIKE CONCAT('%', #{q.keyword}, '%'))
                </if>
            </where>
            ORDER BY a.id DESC
            </script>
            """)
    IPage<Map<String, Object>> pageWithWarehouse(Page<Map<String, Object>> page, @Param("q") MasterQuery q);
}
