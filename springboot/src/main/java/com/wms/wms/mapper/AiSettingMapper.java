package com.wms.wms.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;
import java.util.Map;

/** AI 全局设置（键值表，用 Map 承载，避免为一个 4 列的表再造一套实体/Mapper） */
@Mapper
public interface AiSettingMapper {

    @Select("SELECT setting_key AS settingKey, setting_value AS settingValue, value_type AS valueType,"
            + " remark FROM sys_ai_setting ORDER BY setting_key")
    List<Map<String, Object>> list();

    @Update("INSERT INTO sys_ai_setting (setting_key, setting_value, value_type, remark)"
            + " VALUES (#{key}, #{value}, #{type}, #{remark})"
            + " ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)")
    int upsert(@Param("key") String key,
               @Param("value") String value,
               @Param("type") String type,
               @Param("remark") String remark);
}
