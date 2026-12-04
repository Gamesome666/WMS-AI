package com.wms;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * 智能仓储 WMS 主后端启动类。
 * <p>Mapper 统一放在 *.mapper 包下并使用 @Mapper 注解（由 MyBatis 自动注册）。</p>
 */
@SpringBootApplication
@EnableScheduling
@MapperScan(basePackages = {
        "com.wms.system.mapper",
        "com.wms.wms.mapper",
        "com.wms.security.mapper"
})
public class WmsApplication {
    public static void main(String[] args) {
        SpringApplication.run(WmsApplication.class, args);
    }
}
