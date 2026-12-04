-- =============================================================================
--  智能仓储 WMS 系统 · 建库脚本
--  MySQL 8.0+ / 9.x   utf8mb4
--  包含：system 权限体系 + wms 业务表 + ai 多 Agent 会话/步骤表 + 演示数据
--  演示账号：admin / 123456      keeper / 123456      user / 123456
-- =============================================================================

DROP DATABASE IF EXISTS `wms`;
CREATE DATABASE `wms` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `wms`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- =============================================================================
--  一、system 权限与认证
-- =============================================================================

CREATE TABLE `sys_user` (
  `user_id`     BIGINT       NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username`    VARCHAR(50)  NOT NULL                COMMENT '登录账号',
  `password`    VARCHAR(100) NOT NULL                COMMENT 'BCrypt 密码',
  `nickname`    VARCHAR(50)  NOT NULL DEFAULT ''     COMMENT '昵称',
  `dept_name`   VARCHAR(50)           DEFAULT NULL   COMMENT '部门',
  `email`       VARCHAR(100)          DEFAULT NULL   COMMENT '邮箱',
  `phone`       VARCHAR(20)           DEFAULT NULL   COMMENT '手机号',
  `sex`         CHAR(1)               DEFAULT '0'    COMMENT '性别 0未知 1男 2女',
  `avatar`      VARCHAR(255)          DEFAULT NULL   COMMENT '头像',
  `status`      TINYINT      NOT NULL DEFAULT 1      COMMENT '1正常 0停用',
  `login_ip`    VARCHAR(64)           DEFAULT NULL   COMMENT '最后登录IP',
  `login_date`  DATETIME              DEFAULT NULL   COMMENT '最后登录时间',
  `remark`      VARCHAR(500)          DEFAULT NULL,
  `del_flag`    TINYINT      NOT NULL DEFAULT 0      COMMENT '0存在 1删除',
  `create_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`user_id`),
  UNIQUE KEY `uk_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

CREATE TABLE `sys_role` (
  `role_id`     BIGINT      NOT NULL AUTO_INCREMENT COMMENT '角色ID',
  `role_name`   VARCHAR(50) NOT NULL                COMMENT '角色名称',
  `role_key`    VARCHAR(50) NOT NULL                COMMENT '角色标识',
  `role_sort`   INT         NOT NULL DEFAULT 0      COMMENT '排序',
  `status`      TINYINT     NOT NULL DEFAULT 1      COMMENT '1正常 0停用',
  `remark`      VARCHAR(500)         DEFAULT NULL,
  `del_flag`    TINYINT     NOT NULL DEFAULT 0,
  `create_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`role_id`),
  UNIQUE KEY `uk_role_key` (`role_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色表';

CREATE TABLE `sys_menu` (
  `menu_id`     BIGINT      NOT NULL AUTO_INCREMENT COMMENT '菜单ID',
  `menu_name`   VARCHAR(50) NOT NULL                COMMENT '菜单名称',
  `parent_id`   BIGINT      NOT NULL DEFAULT 0      COMMENT '父菜单ID',
  `order_num`   INT         NOT NULL DEFAULT 0      COMMENT '排序',
  `path`        VARCHAR(200)         DEFAULT ''     COMMENT '路由路径',
  `component`   VARCHAR(255)         DEFAULT NULL   COMMENT '组件路径(相对 views)',
  `query`       VARCHAR(255)         DEFAULT NULL   COMMENT '路由参数',
  `is_frame`    TINYINT     NOT NULL DEFAULT 0      COMMENT '是否外链',
  `is_cache`    TINYINT     NOT NULL DEFAULT 1      COMMENT '是否缓存',
  `menu_type`   CHAR(1)     NOT NULL DEFAULT 'C'    COMMENT 'M目录 C菜单 F按钮',
  `visible`     TINYINT     NOT NULL DEFAULT 1      COMMENT '1显示 0隐藏',
  `status`      TINYINT     NOT NULL DEFAULT 1      COMMENT '1正常 0停用',
  `perms`       VARCHAR(100)         DEFAULT NULL   COMMENT '权限标识',
  `icon`        VARCHAR(100)         DEFAULT '#'    COMMENT '图标',
  `redirect`    VARCHAR(255)         DEFAULT NULL   COMMENT '重定向',
  `create_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`menu_id`),
  KEY `idx_parent` (`parent_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='菜单表';

CREATE TABLE `sys_user_role` (
  `user_id` BIGINT NOT NULL,
  `role_id` BIGINT NOT NULL,
  PRIMARY KEY (`user_id`,`role_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户角色关联';

CREATE TABLE `sys_role_menu` (
  `role_id` BIGINT NOT NULL,
  `menu_id` BIGINT NOT NULL,
  PRIMARY KEY (`role_id`,`menu_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='角色菜单关联';

CREATE TABLE `sys_token_blacklist` (
  `id`          BIGINT      NOT NULL AUTO_INCREMENT,
  `token_hash`  CHAR(64)    NOT NULL COMMENT 'Token SHA-256',
  `user_id`     BIGINT               DEFAULT NULL,
  `username`    VARCHAR(50)          DEFAULT NULL,
  `expire_time` DATETIME    NOT NULL COMMENT '原 Token 过期时间',
  `create_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_token_hash` (`token_hash`),
  KEY `idx_expire` (`expire_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='JWT 退出黑名单';

CREATE TABLE `sys_login_log` (
  `id`          BIGINT      NOT NULL AUTO_INCREMENT,
  `username`    VARCHAR(50)          DEFAULT NULL,
  `ip`          VARCHAR(64)          DEFAULT NULL,
  `user_agent`  VARCHAR(500)         DEFAULT NULL,
  `status`      TINYINT     NOT NULL DEFAULT 1 COMMENT '1成功 0失败',
  `msg`         VARCHAR(255)         DEFAULT NULL,
  `create_time` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_time` (`create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='登录日志';

-- =============================================================================
--  二、wms 主数据：仓库 / 库区 / 库位 / 分类 / 商品 / 供应商 / 客户
-- =============================================================================

CREATE TABLE `wms_warehouse` (
  `id`             BIGINT       NOT NULL AUTO_INCREMENT,
  `warehouse_code` VARCHAR(32)  NOT NULL COMMENT '仓库编码',
  `warehouse_name` VARCHAR(64)  NOT NULL COMMENT '仓库名称',
  `address`        VARCHAR(200)          DEFAULT NULL,
  `manager`        VARCHAR(32)           DEFAULT NULL COMMENT '负责人',
  `phone`          VARCHAR(20)           DEFAULT NULL,
  `area_size`      DECIMAL(12,2)         DEFAULT 0 COMMENT '面积(㎡)',
  `status`         TINYINT      NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
  `remark`         VARCHAR(500)          DEFAULT NULL,
  `del_flag`       TINYINT      NOT NULL DEFAULT 0,
  `create_time`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_wh_code` (`warehouse_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='仓库';

CREATE TABLE `wms_area` (
  `id`           BIGINT      NOT NULL AUTO_INCREMENT,
  `warehouse_id` BIGINT      NOT NULL COMMENT '所属仓库',
  `area_code`    VARCHAR(32) NOT NULL COMMENT '库区编码',
  `area_name`    VARCHAR(64) NOT NULL COMMENT '库区名称',
  `area_type`    VARCHAR(20) NOT NULL DEFAULT 'normal' COMMENT 'normal常温 cold冷藏 hazard危化 return退货',
  `temperature`  VARCHAR(20)          DEFAULT NULL COMMENT '温区说明',
  `status`       TINYINT     NOT NULL DEFAULT 1,
  `remark`       VARCHAR(500)         DEFAULT NULL,
  `del_flag`     TINYINT     NOT NULL DEFAULT 0,
  `create_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_area_wh` (`warehouse_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库区';

CREATE TABLE `wms_location` (
  `id`            BIGINT      NOT NULL AUTO_INCREMENT,
  `warehouse_id`  BIGINT      NOT NULL COMMENT '所属仓库',
  `area_id`       BIGINT      NOT NULL COMMENT '所属库区',
  `location_code` VARCHAR(32) NOT NULL COMMENT '库位编码',
  `location_name` VARCHAR(64) NOT NULL COMMENT '库位名称',
  `location_type` VARCHAR(20) NOT NULL DEFAULT 'shelf' COMMENT 'shelf货架 pallet托盘 floor地堆',
  `max_capacity`  DECIMAL(12,2)        DEFAULT 0 COMMENT '容量上限',
  `status`        TINYINT     NOT NULL DEFAULT 1 COMMENT '1可用 0禁用',
  `remark`        VARCHAR(500)         DEFAULT NULL,
  `del_flag`      TINYINT     NOT NULL DEFAULT 0,
  `create_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_loc_code` (`location_code`),
  KEY `idx_loc_area` (`area_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库位';

CREATE TABLE `wms_category` (
  `id`            BIGINT      NOT NULL AUTO_INCREMENT,
  `parent_id`     BIGINT      NOT NULL DEFAULT 0,
  `category_code` VARCHAR(32) NOT NULL,
  `category_name` VARCHAR(64) NOT NULL,
  `order_num`     INT         NOT NULL DEFAULT 0,
  `status`        TINYINT     NOT NULL DEFAULT 1,
  `remark`        VARCHAR(500)         DEFAULT NULL,
  `del_flag`      TINYINT     NOT NULL DEFAULT 0,
  `create_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cat_code` (`category_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品分类';

CREATE TABLE `wms_goods` (
  `id`              BIGINT       NOT NULL AUTO_INCREMENT,
  `goods_code`      VARCHAR(32)  NOT NULL COMMENT '商品编码',
  `goods_name`      VARCHAR(128) NOT NULL COMMENT '商品名称',
  `category_id`     BIGINT       NOT NULL,
  `spec`            VARCHAR(100)          DEFAULT NULL COMMENT '规格',
  `unit`            VARCHAR(16)  NOT NULL DEFAULT '件' COMMENT '单位',
  `barcode`         VARCHAR(64)           DEFAULT NULL,
  `brand`           VARCHAR(64)           DEFAULT NULL,
  `safety_stock_min` DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '安全库存下限',
  `safety_stock_max` DECIMAL(12,2) NOT NULL DEFAULT 0 COMMENT '安全库存上限(超储线)',
  `shelf_life_days` INT                   DEFAULT 0 COMMENT '保质期天数 0=不管控',
  `batch_managed`   TINYINT      NOT NULL DEFAULT 1 COMMENT '1批次管理 0不管控',
  `purchase_price`  DECIMAL(12,2)         DEFAULT 0,
  `sale_price`      DECIMAL(12,2)         DEFAULT 0,
  `image`           VARCHAR(255)          DEFAULT NULL,
  `status`          TINYINT      NOT NULL DEFAULT 1,
  `remark`          VARCHAR(500)          DEFAULT NULL,
  `del_flag`        TINYINT      NOT NULL DEFAULT 0,
  `create_time`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_goods_code` (`goods_code`),
  KEY `idx_goods_cat` (`category_id`),
  KEY `idx_goods_name` (`goods_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='商品档案';

CREATE TABLE `wms_supplier` (
  `id`            BIGINT      NOT NULL AUTO_INCREMENT,
  `supplier_code` VARCHAR(32) NOT NULL,
  `supplier_name` VARCHAR(128) NOT NULL,
  `contact`       VARCHAR(32)          DEFAULT NULL,
  `phone`         VARCHAR(20)          DEFAULT NULL,
  `email`         VARCHAR(100)         DEFAULT NULL,
  `address`       VARCHAR(200)         DEFAULT NULL,
  `status`        TINYINT     NOT NULL DEFAULT 1,
  `remark`        VARCHAR(500)         DEFAULT NULL,
  `del_flag`      TINYINT     NOT NULL DEFAULT 0,
  `create_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sup_code` (`supplier_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商';

CREATE TABLE `wms_customer` (
  `id`            BIGINT      NOT NULL AUTO_INCREMENT,
  `customer_code` VARCHAR(32) NOT NULL,
  `customer_name` VARCHAR(128) NOT NULL,
  `contact`       VARCHAR(32)          DEFAULT NULL,
  `phone`         VARCHAR(20)          DEFAULT NULL,
  `email`         VARCHAR(100)         DEFAULT NULL,
  `address`       VARCHAR(200)         DEFAULT NULL,
  `status`        TINYINT     NOT NULL DEFAULT 1,
  `remark`        VARCHAR(500)         DEFAULT NULL,
  `del_flag`      TINYINT     NOT NULL DEFAULT 0,
  `create_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_cus_code` (`customer_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户';

-- =============================================================================
--  三、wms 单据：入库 / 出库 / 移库 / 调整 / 盘点 / 冻结
--  单据状态统一：0草稿 1待审核 2已完成 3已作废
-- =============================================================================

CREATE TABLE `wms_inbound_order` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT,
  `order_no`      VARCHAR(32)  NOT NULL COMMENT '入库单号 RK+日期+流水',
  `warehouse_id`  BIGINT       NOT NULL,
  `supplier_id`   BIGINT                DEFAULT NULL,
  `order_type`    VARCHAR(20)  NOT NULL DEFAULT 'purchase' COMMENT 'purchase采购 return退货 other其他',
  `status`        TINYINT      NOT NULL DEFAULT 0 COMMENT '0草稿 1待审核 2已入库 3已作废',
  `total_qty`     DECIMAL(14,2) NOT NULL DEFAULT 0,
  `total_amount`  DECIMAL(14,2) NOT NULL DEFAULT 0,
  `creator`       VARCHAR(50)           DEFAULT NULL,
  `creator_id`    BIGINT                DEFAULT NULL,
  `auditor`       VARCHAR(50)           DEFAULT NULL,
  `audit_time`    DATETIME              DEFAULT NULL,
  `inbound_time`  DATETIME              DEFAULT NULL,
  `source`        VARCHAR(20)  NOT NULL DEFAULT 'manual' COMMENT 'manual人工 ai AI草稿',
  `remark`        VARCHAR(500)          DEFAULT NULL,
  `del_flag`      TINYINT      NOT NULL DEFAULT 0,
  `create_time`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_in_no` (`order_no`),
  KEY `idx_in_status` (`status`),
  KEY `idx_in_wh` (`warehouse_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='入库单';

CREATE TABLE `wms_inbound_detail` (
  `id`              BIGINT        NOT NULL AUTO_INCREMENT,
  `order_id`        BIGINT        NOT NULL,
  `goods_id`        BIGINT        NOT NULL,
  `location_id`     BIGINT        NOT NULL,
  `batch_no`        VARCHAR(64)            DEFAULT NULL,
  `quantity`        DECIMAL(14,2) NOT NULL DEFAULT 0,
  `price`           DECIMAL(12,2) NOT NULL DEFAULT 0,
  `amount`          DECIMAL(14,2) NOT NULL DEFAULT 0,
  `production_date` DATE                   DEFAULT NULL,
  `expiry_date`     DATE                   DEFAULT NULL,
  `remark`          VARCHAR(255)           DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_ind_order` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='入库单明细';

CREATE TABLE `wms_outbound_order` (
  `id`            BIGINT       NOT NULL AUTO_INCREMENT,
  `order_no`      VARCHAR(32)  NOT NULL COMMENT '出库单号 CK+日期+流水',
  `warehouse_id`  BIGINT       NOT NULL,
  `customer_id`   BIGINT                DEFAULT NULL,
  `order_type`    VARCHAR(20)  NOT NULL DEFAULT 'sale' COMMENT 'sale销售 transfer调拨 other其他',
  `status`        TINYINT      NOT NULL DEFAULT 0,
  `total_qty`     DECIMAL(14,2) NOT NULL DEFAULT 0,
  `total_amount`  DECIMAL(14,2) NOT NULL DEFAULT 0,
  `creator`       VARCHAR(50)           DEFAULT NULL,
  `creator_id`    BIGINT                DEFAULT NULL,
  `auditor`       VARCHAR(50)           DEFAULT NULL,
  `audit_time`    DATETIME              DEFAULT NULL,
  `outbound_time` DATETIME              DEFAULT NULL,
  `source`        VARCHAR(20)  NOT NULL DEFAULT 'manual',
  `remark`        VARCHAR(500)          DEFAULT NULL,
  `del_flag`      TINYINT      NOT NULL DEFAULT 0,
  `create_time`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_out_no` (`order_no`),
  KEY `idx_out_status` (`status`),
  KEY `idx_out_wh` (`warehouse_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='出库单';

CREATE TABLE `wms_outbound_detail` (
  `id`          BIGINT        NOT NULL AUTO_INCREMENT,
  `order_id`    BIGINT        NOT NULL,
  `goods_id`    BIGINT        NOT NULL,
  `location_id` BIGINT        NOT NULL,
  `batch_no`    VARCHAR(64)            DEFAULT NULL,
  `quantity`    DECIMAL(14,2) NOT NULL DEFAULT 0,
  `price`       DECIMAL(12,2) NOT NULL DEFAULT 0,
  `amount`      DECIMAL(14,2) NOT NULL DEFAULT 0,
  `remark`      VARCHAR(255)           DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_outd_order` (`order_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='出库单明细';

CREATE TABLE `wms_transfer_order` (
  `id`               BIGINT        NOT NULL AUTO_INCREMENT,
  `order_no`         VARCHAR(32)   NOT NULL COMMENT '移库单号 YK+日期+流水',
  `warehouse_id`     BIGINT        NOT NULL,
  `from_location_id` BIGINT        NOT NULL,
  `to_location_id`   BIGINT        NOT NULL,
  `goods_id`         BIGINT        NOT NULL,
  `batch_no`         VARCHAR(64)            DEFAULT NULL,
  `quantity`         DECIMAL(14,2) NOT NULL DEFAULT 0,
  `status`           TINYINT       NOT NULL DEFAULT 0,
  `creator`          VARCHAR(50)            DEFAULT NULL,
  `creator_id`       BIGINT                 DEFAULT NULL,
  `auditor`          VARCHAR(50)            DEFAULT NULL,
  `audit_time`       DATETIME               DEFAULT NULL,
  `remark`           VARCHAR(500)           DEFAULT NULL,
  `del_flag`         TINYINT       NOT NULL DEFAULT 0,
  `create_time`      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_tr_no` (`order_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='移库单';

CREATE TABLE `wms_stock_adjust` (
  `id`            BIGINT        NOT NULL AUTO_INCREMENT,
  `order_no`      VARCHAR(32)   NOT NULL COMMENT '调整单号 TZ+日期+流水',
  `warehouse_id`  BIGINT        NOT NULL,
  `location_id`   BIGINT        NOT NULL,
  `goods_id`      BIGINT        NOT NULL,
  `batch_no`      VARCHAR(64)            DEFAULT NULL,
  `adjust_type`   VARCHAR(20)   NOT NULL DEFAULT 'profit' COMMENT 'profit盘盈 loss盘亏',
  `before_qty`    DECIMAL(14,2) NOT NULL DEFAULT 0,
  `adjust_qty`    DECIMAL(14,2) NOT NULL DEFAULT 0 COMMENT '调整数量(正数)',
  `after_qty`     DECIMAL(14,2) NOT NULL DEFAULT 0,
  `reason`        VARCHAR(255)           DEFAULT NULL,
  `status`        TINYINT       NOT NULL DEFAULT 0,
  `creator`       VARCHAR(50)            DEFAULT NULL,
  `creator_id`    BIGINT                 DEFAULT NULL,
  `auditor`       VARCHAR(50)            DEFAULT NULL,
  `audit_time`    DATETIME               DEFAULT NULL,
  `del_flag`      TINYINT       NOT NULL DEFAULT 0,
  `create_time`   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_adj_no` (`order_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存调整单';

CREATE TABLE `wms_check_order` (
  `id`           BIGINT      NOT NULL AUTO_INCREMENT,
  `order_no`     VARCHAR(32) NOT NULL COMMENT '盘点单号 PD+日期+流水',
  `warehouse_id` BIGINT      NOT NULL,
  `check_type`   VARCHAR(20) NOT NULL DEFAULT 'partial' COMMENT 'full全盘 partial抽盘',
  `status`       TINYINT     NOT NULL DEFAULT 0 COMMENT '0草稿 1盘点中 2已完成 3已作废',
  `total_items`  INT         NOT NULL DEFAULT 0,
  `diff_items`   INT         NOT NULL DEFAULT 0,
  `creator`      VARCHAR(50)          DEFAULT NULL,
  `creator_id`   BIGINT               DEFAULT NULL,
  `checker`      VARCHAR(50)          DEFAULT NULL,
  `check_time`   DATETIME             DEFAULT NULL,
  `remark`       VARCHAR(500)         DEFAULT NULL,
  `del_flag`     TINYINT     NOT NULL DEFAULT 0,
  `create_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_ck_no` (`order_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存盘点单';

CREATE TABLE `wms_check_detail` (
  `id`          BIGINT        NOT NULL AUTO_INCREMENT,
  `check_id`    BIGINT        NOT NULL,
  `location_id` BIGINT        NOT NULL,
  `goods_id`    BIGINT        NOT NULL,
  `batch_no`    VARCHAR(64)            DEFAULT NULL,
  `book_qty`    DECIMAL(14,2) NOT NULL DEFAULT 0 COMMENT '账面数量',
  `actual_qty`  DECIMAL(14,2)          DEFAULT NULL COMMENT '实盘数量 空=未盘',
  `diff_qty`    DECIMAL(14,2)          DEFAULT NULL,
  `remark`      VARCHAR(255)           DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_ckd_check` (`check_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='盘点明细';

CREATE TABLE `wms_freeze_order` (
  `id`             BIGINT        NOT NULL AUTO_INCREMENT,
  `order_no`       VARCHAR(32)   NOT NULL COMMENT '冻结单号 DJ+日期+流水',
  `warehouse_id`   BIGINT        NOT NULL,
  `location_id`    BIGINT        NOT NULL,
  `goods_id`       BIGINT        NOT NULL,
  `batch_no`       VARCHAR(64)            DEFAULT NULL,
  `freeze_qty`     DECIMAL(14,2) NOT NULL DEFAULT 0,
  `status`         TINYINT       NOT NULL DEFAULT 1 COMMENT '1冻结中 2已解冻',
  `reason`         VARCHAR(255)           DEFAULT NULL,
  `creator`        VARCHAR(50)            DEFAULT NULL,
  `creator_id`     BIGINT                 DEFAULT NULL,
  `unfreeze_by`    VARCHAR(50)            DEFAULT NULL,
  `unfreeze_time`  DATETIME               DEFAULT NULL,
  `del_flag`       TINYINT       NOT NULL DEFAULT 0,
  `create_time`    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_fr_no` (`order_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存冻结单';

-- =============================================================================
--  四、wms 库存与流水
-- =============================================================================

CREATE TABLE `wms_stock` (
  `id`              BIGINT        NOT NULL AUTO_INCREMENT,
  `warehouse_id`    BIGINT        NOT NULL,
  `area_id`         BIGINT        NOT NULL,
  `location_id`     BIGINT        NOT NULL,
  `goods_id`        BIGINT        NOT NULL,
  `batch_no`        VARCHAR(64)   NOT NULL DEFAULT '',
  `quantity`        DECIMAL(14,2) NOT NULL DEFAULT 0 COMMENT '在库量',
  `frozen_qty`      DECIMAL(14,2) NOT NULL DEFAULT 0 COMMENT '冻结量',
  `production_date` DATE                   DEFAULT NULL,
  `expiry_date`     DATE                   DEFAULT NULL,
  `last_in_time`    DATETIME               DEFAULT NULL,
  `last_out_time`   DATETIME               DEFAULT NULL,
  `create_time`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_stock` (`warehouse_id`,`location_id`,`goods_id`,`batch_no`),
  KEY `idx_stock_goods` (`goods_id`),
  KEY `idx_stock_expiry` (`expiry_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='实时库存(按 库位+商品+批次)';

CREATE TABLE `wms_stock_flow` (
  `id`           BIGINT        NOT NULL AUTO_INCREMENT,
  `biz_type`     VARCHAR(20)   NOT NULL COMMENT 'in入库 out出库 transfer移库 adjust调整 check盘点 freeze冻结 unfreeze解冻',
  `biz_order_no` VARCHAR(32)            DEFAULT NULL COMMENT '来源单号',
  `warehouse_id` BIGINT        NOT NULL,
  `location_id`  BIGINT        NOT NULL,
  `goods_id`     BIGINT        NOT NULL,
  `batch_no`     VARCHAR(64)            DEFAULT NULL,
  `change_qty`   DECIMAL(14,2) NOT NULL DEFAULT 0 COMMENT '正增负减',
  `before_qty`   DECIMAL(14,2) NOT NULL DEFAULT 0,
  `after_qty`    DECIMAL(14,2) NOT NULL DEFAULT 0,
  `operator`     VARCHAR(50)            DEFAULT NULL,
  `remark`       VARCHAR(255)           DEFAULT NULL,
  `create_time`  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_flow_goods` (`goods_id`),
  KEY `idx_flow_time` (`create_time`),
  KEY `idx_flow_biz` (`biz_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存流水';

-- =============================================================================
--  五、ai 多 Agent：会话 / 消息 / 执行步骤 / 运行记录
-- =============================================================================

CREATE TABLE `ai_session` (
  `id`          BIGINT       NOT NULL AUTO_INCREMENT,
  `session_id`  VARCHAR(64)  NOT NULL COMMENT '业务会话ID(UUID)',
  `user_id`     BIGINT       NOT NULL,
  `username`    VARCHAR(50)           DEFAULT NULL,
  `title`       VARCHAR(200) NOT NULL DEFAULT '新会话',
  `model`       VARCHAR(64)  NOT NULL DEFAULT 'deepseek-v4.1-flash',
  `message_count` INT        NOT NULL DEFAULT 0,
  `status`      TINYINT      NOT NULL DEFAULT 1 COMMENT '1正常 0归档',
  `create_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `update_time` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_session_id` (`session_id`),
  KEY `idx_ai_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 会话';

CREATE TABLE `ai_message` (
  `id`           BIGINT      NOT NULL AUTO_INCREMENT,
  `session_id`   VARCHAR(64) NOT NULL,
  `user_id`      BIGINT               DEFAULT NULL,
  `role`         VARCHAR(16) NOT NULL COMMENT 'user/assistant/system',
  `content`      MEDIUMTEXT  NOT NULL,
  `references_json` TEXT               DEFAULT NULL COMMENT 'AI 回答引用的可跳转实体(JSON)',
  `agents_used`  INT         NOT NULL DEFAULT 0,
  `tool_calls`   INT         NOT NULL DEFAULT 0,
  `duration_ms`  INT         NOT NULL DEFAULT 0,
  `status`       TINYINT     NOT NULL DEFAULT 1 COMMENT '1完成 0失败 2进行中',
  `create_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_msg_session` (`session_id`,`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 消息';

CREATE TABLE `ai_execution_step` (
  `id`           BIGINT      NOT NULL AUTO_INCREMENT,
  `session_id`   VARCHAR(64) NOT NULL,
  `message_id`   BIGINT               DEFAULT NULL COMMENT '归属的 assistant 消息',
  `step_no`      INT         NOT NULL DEFAULT 0,
  `step_type`    VARCHAR(24) NOT NULL COMMENT 'plan/delegate/tool_start/tool_end/summary/answer/error',
  `agent_name`   VARCHAR(64)          DEFAULT NULL,
  `agent_label`  VARCHAR(64)          DEFAULT NULL,
  `tool_name`    VARCHAR(64)          DEFAULT NULL,
  `status`       VARCHAR(16) NOT NULL DEFAULT 'running' COMMENT 'running/success/error',
  `title`        VARCHAR(255)         DEFAULT NULL COMMENT '人类可读描述',
  `input_json`   TEXT                 DEFAULT NULL,
  `output_json`  MEDIUMTEXT           DEFAULT NULL,
  `summary`      VARCHAR(500)         DEFAULT NULL COMMENT '结果摘要',
  `duration_ms`  INT         NOT NULL DEFAULT 0,
  `create_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_step_msg` (`message_id`,`step_no`),
  KEY `idx_step_session` (`session_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 执行步骤(时间线)';

CREATE TABLE `ai_run` (
  `id`           BIGINT      NOT NULL AUTO_INCREMENT,
  `session_id`   VARCHAR(64) NOT NULL,
  `user_id`      BIGINT               DEFAULT NULL,
  `question`     TEXT                 DEFAULT NULL,
  `answer`       MEDIUMTEXT           DEFAULT NULL,
  `agents_used`  INT         NOT NULL DEFAULT 0,
  `tool_calls`   INT         NOT NULL DEFAULT 0,
  `duration_ms`  INT         NOT NULL DEFAULT 0,
  `status`       VARCHAR(16) NOT NULL DEFAULT 'running' COMMENT 'running/success/error/cancelled',
  `error_msg`    VARCHAR(500)         DEFAULT NULL,
  `create_time`  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_run_session` (`session_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 单轮运行记录';

SET FOREIGN_KEY_CHECKS = 1;

-- =============================================================================
--  六、演示数据
-- =============================================================================

-- 用户（密码统一 123456，BCrypt）
INSERT INTO `sys_user` (`user_id`,`username`,`password`,`nickname`,`dept_name`,`email`,`phone`,`sex`,`status`,`remark`) VALUES
(1,'admin','$2a$10$ygkPoD.HM9x4HjEjqn0cxuGHQVU4g3W/O5UIL4BMpX2imvmiMKvr.','系统管理员','信息技术部','admin@wms.local','13800000001','1',1,'超级管理员'),
(2,'keeper','$2a$10$ygkPoD.HM9x4HjEjqn0cxuGHQVU4g3W/O5UIL4BMpX2imvmiMKvr.','王仓管','仓储部','keeper@wms.local','13800000002','1',1,'仓库管理员'),
(3,'user','$2a$10$ygkPoD.HM9x4HjEjqn0cxuGHQVU4g3W/O5UIL4BMpX2imvmiMKvr.','李普通','市场部','user@wms.local','13800000003','2',1,'普通用户');

INSERT INTO `sys_role` (`role_id`,`role_name`,`role_key`,`role_sort`,`status`,`remark`) VALUES
(1,'超级管理员','admin',1,1,'拥有全部权限'),
(2,'仓库管理员','keeper',2,1,'业务单据与库存作业'),
(3,'普通用户','user',3,1,'前台查询与 AI 助手');

INSERT INTO `sys_user_role` (`user_id`,`role_id`) VALUES (1,1),(2,2),(3,3);

-- 菜单：目录 M / 菜单 C，component 为 views 下相对路径
INSERT INTO `sys_menu` (`menu_id`,`menu_name`,`parent_id`,`order_num`,`path`,`component`,`menu_type`,`visible`,`status`,`perms`,`icon`,`redirect`) VALUES
(1 ,'系统管理'   ,0 ,90,'/system','Layout'          ,'M',1,1,NULL,'Setting' ,'/system/user'),
(2 ,'用户管理'   ,1 ,1 ,'user'   ,'system/user/index' ,'C',1,1,'system:user:list','User'    ,NULL),
(3 ,'角色管理'   ,1 ,2 ,'role'   ,'system/role/index' ,'C',1,1,'system:role:list','UserFilled',NULL),
(4 ,'菜单管理'   ,1 ,3 ,'menu'   ,'system/menu/index' ,'C',1,1,'system:menu:list','Menu'    ,NULL),

(10,'基础资料'   ,0 ,80,'/base'  ,'Layout'            ,'M',1,1,NULL,'Files'   ,'/base/warehouse'),
(11,'仓库管理'   ,10,1 ,'warehouse','wms/warehouse/index','C',1,1,'wms:warehouse:list','OfficeBuilding',NULL),
(12,'库区管理'   ,10,2 ,'area'   ,'wms/area/index'    ,'C',1,1,'wms:area:list','Grid'    ,NULL),
(13,'库位管理'   ,10,3 ,'location','wms/location/index','C',1,1,'wms:location:list','Location',NULL),
(14,'商品分类'   ,10,4 ,'category','wms/category/index','C',1,1,'wms:category:list','CollectionTag',NULL),
(15,'商品档案'   ,10,5 ,'goods'  ,'wms/goods/index'   ,'C',1,1,'wms:goods:list','Goods'   ,NULL),
(16,'供应商管理' ,10,6 ,'supplier','wms/supplier/index','C',1,1,'wms:supplier:list','Van'     ,NULL),
(17,'客户管理'   ,10,7 ,'customer','wms/customer/index','C',1,1,'wms:customer:list','Avatar'  ,NULL),

(20,'单据管理'   ,0 ,70,'/order' ,'Layout'            ,'M',1,1,NULL,'Document',NULL),
(21,'入库单'     ,20,1 ,'inbound','wms/inbound/index' ,'C',1,1,'wms:inbound:list','Download',NULL),
(22,'出库单'     ,20,2 ,'outbound','wms/outbound/index','C',1,1,'wms:outbound:list','Upload',NULL),

(30,'库存管理'   ,0 ,60,'/stock' ,'Layout'            ,'M',1,1,NULL,'Box'      ,'/stock/list'),
(31,'实时库存'   ,30,1 ,'list'   ,'wms/stock/index'   ,'C',1,1,'wms:stock:list','DataLine',NULL),
(32,'库存流水'   ,30,2 ,'flow'   ,'wms/stock/flow'    ,'C',1,1,'wms:stock:flow','Sort'    ,NULL),
(33,'移库作业'   ,30,3 ,'transfer','wms/transfer/index','C',1,1,'wms:transfer:list','Switch',NULL),
(34,'库存调整'   ,30,4 ,'adjust' ,'wms/adjust/index'  ,'C',1,1,'wms:adjust:list','EditPen',NULL),
(35,'库存盘点'   ,30,5 ,'check'  ,'wms/check/index'   ,'C',1,1,'wms:check:list','Tickets',NULL),
(36,'冻结解冻'   ,30,6 ,'freeze' ,'wms/freeze/index'  ,'C',1,1,'wms:freeze:list','Lock'    ,NULL),

(40,'预警中心'   ,0 ,50,'/alert' ,'Layout'            ,'M',1,1,NULL,'Warning',NULL),
(41,'库存预警'   ,40,1 ,'list'   ,'wms/alert/index'   ,'C',1,1,'wms:alert:list','Bell',NULL),

(50,'数据看板'   ,0 ,40,'/board' ,'Layout'            ,'M',1,1,NULL,'DataAnalysis',NULL),
(51,'首页看板'   ,50,1 ,'index'  ,'dashboard/index'   ,'C',1,1,'wms:dashboard:view','Odometer',NULL),

(60,'智能助手'   ,0 ,30,'/agent' ,'Layout'            ,'M',1,1,NULL,'ChatDotRound',NULL),
(61,'AI 仓储助手',60,1 ,'chat'   ,'agent/chat'        ,'C',1,1,'agent:chat','MagicStick',NULL);

-- 角色菜单：管理员=全部；仓管=基础资料+单据+库存+预警+看板+AI；普通用户=仅 AI
INSERT INTO `sys_role_menu` (`role_id`,`menu_id`) SELECT 1, `menu_id` FROM `sys_menu`;
INSERT INTO `sys_role_menu` (`role_id`,`menu_id`) VALUES
(2,10),(2,11),(2,12),(2,13),(2,14),(2,15),(2,16),(2,17),
(2,20),(2,21),(2,22),
(2,30),(2,31),(2,32),(2,33),(2,34),(2,35),(2,36),
(2,40),(2,41),(2,50),(2,51),(2,60),(2,61),
(3,60),(3,61);

-- 仓库
INSERT INTO `wms_warehouse` (`id`,`warehouse_code`,`warehouse_name`,`address`,`manager`,`phone`,`area_size`,`status`,`remark`) VALUES
(1,'WH001','中央仓','北京市大兴区物流园 A 座','王仓管','13800000002',12000.00,1,'主仓，覆盖华北'),
(2,'WH002','华东分仓','上海市青浦区仓储路 88 号','赵主管','13800000009',6800.00,1,'华东区域分仓');

-- 库区
INSERT INTO `wms_area` (`id`,`warehouse_id`,`area_code`,`area_name`,`area_type`,`temperature`,`status`) VALUES
(1,1,'A-01','A区常温存储区','normal','15~25℃',1),
(2,1,'B-01','B区冷藏存储区','cold','2~8℃',1),
(3,1,'C-01','C区退货暂存区','return','常温',1),
(4,2,'E-01','E区常温存储区','normal','15~25℃',1),
(5,2,'E-02','E区冷藏存储区','cold','0~5℃',1);

-- 库位
INSERT INTO `wms_location` (`id`,`warehouse_id`,`area_id`,`location_code`,`location_name`,`location_type`,`max_capacity`,`status`) VALUES
(1 ,1,1,'A-01-01','A区1排1层','shelf'  ,500,1),
(2 ,1,1,'A-01-02','A区1排2层','shelf'  ,500,1),
(3 ,1,1,'A-01-03','A区1排3层','shelf'  ,500,1),
(4 ,1,1,'A-02-01','A区2排1层','shelf'  ,500,1),
(5 ,1,1,'A-02-02','A区2排2层','shelf'  ,500,1),
(6 ,1,1,'A-03-01','A区3排1层','pallet' ,800,1),
(7 ,1,1,'A-03-02','A区3排2层','pallet' ,800,1),
(8 ,1,2,'B-01-01','B区冷藏1号位','shelf' ,300,1),
(9 ,1,2,'B-01-02','B区冷藏2号位','shelf' ,300,1),
(10,1,2,'B-02-01','B区冷藏3号位','pallet',300,1),
(11,1,3,'C-01-01','C区退货位','floor'  ,200,1),
(12,2,4,'E-01-01','E区1排1层','shelf'  ,400,1),
(13,2,4,'E-01-02','E区1排2层','shelf'  ,400,1),
(14,2,4,'E-02-01','E区2排1层','pallet' ,600,1),
(15,2,5,'E-03-01','E区冷藏位','shelf'  ,200,1);

-- 商品分类
INSERT INTO `wms_category` (`id`,`parent_id`,`category_code`,`category_name`,`order_num`,`status`) VALUES
(1,0,'C001','数码配件',1,1),
(2,0,'C002','家用电器',2,1),
(3,0,'C003','食品饮料',3,1),
(4,0,'C004','日用百货',4,1),
(5,1,'C00101','充电设备',1,1),
(6,1,'C00102','线材耗材',2,1);

-- 商品（含安全库存上下限、保质期演示数据）
INSERT INTO `wms_goods` (`id`,`goods_code`,`goods_name`,`category_id`,`spec`,`unit`,`barcode`,`brand`,`safety_stock_min`,`safety_stock_max`,`shelf_life_days`,`batch_managed`,`purchase_price`,`sale_price`,`status`) VALUES
(1 ,'G10001','65W 氮化镓充电器',5,'65W/单口','个','6900000000011','闪极',200,900,0 ,1,89.00 ,149.00,1),
(2 ,'G10002','22.5W 快充头'      ,5,'22.5W','个','6900000000028','绿联',150,600,0 ,1,35.00 ,59.00 ,1),
(3 ,'G10003','Type-C 编织数据线' ,6,'1.5m','条','6900000000035','绿联',300,1500,0,1,12.00 ,29.00 ,1),
(4 ,'G10004','无线充电板'        ,5,'15W','个','6900000000042','小米',100,400,0 ,1,69.00 ,119.00,1),
(5 ,'G20001','智能电饭煲'        ,2,'4L','台','6900000000059','美的',50 ,200,0 ,1,299.00,499.00,1),
(6 ,'G20002','空气炸锅'          ,2,'5.5L','台','6900000000066','苏泊尔',40,150,0,1,259.00,399.00,1),
(7 ,'G20003','电热水壶'          ,2,'1.7L','台','6900000000073','九阳',60,240,0 ,1,79.00 ,129.00,1),
(8 ,'G30001','低脂纯牛奶'        ,3,'250ml*12','箱','6900000000080','伊利',120,600,21,1,42.00 ,69.00 ,1),
(9 ,'G30002','苏打气泡水'        ,3,'330ml*24','箱','6900000000097','元气森林',80,400,180,1,55.00,89.00,1),
(10,'G30003','原味酸奶'          ,3,'200g*8','箱','6900000000103','光明',100,500,14,1,32.00,52.00,1),
(11,'G40001','抽纸'              ,4,'3层120抽*8','提','6900000000110','维达',200,1000,0,1,23.00,39.00,1),
(12,'G40002','洗衣凝珠'          ,4,'52颗','瓶','6900000000127','立白',90,360,540,1,29.00,49.00,1);

-- 供应商
INSERT INTO `wms_supplier` (`id`,`supplier_code`,`supplier_name`,`contact`,`phone`,`email`,`address`,`status`,`remark`) VALUES
(1,'S001','深圳市闪极科技有限公司','陈经理','0755-88880001','chen@sharge.cn','深圳市南山区科技园',1,'充电类主供'),
(2,'S002','绿联科技股份有限公司','刘经理','0755-88880002','liu@ugreen.cn','深圳市龙华区',1,'线材/充电'),
(3,'S003','美的集团供应链中心','周经理','0757-88880003','zhou@midea.cn','佛山市顺德区',1,'小家电'),
(4,'S004','伊利集团华北仓','孙经理','010-88880004','sun@yili.cn','北京市通州区',1,'乳制品');

-- 客户
INSERT INTO `wms_customer` (`id`,`customer_code`,`customer_name`,`contact`,`phone`,`email`,`address`,`status`) VALUES
(1,'CU01','京东商城华北区','张采购','010-66660001','zhang@jd.com','北京市大兴区',1),
(2,'CU02','天猫超市华东仓','钱采购','021-66660002','qian@tmall.com','上海市嘉定区',1),
(3,'CU03','永辉超市','吴采购','0591-66660003','wu@yonghui.cn','福州市鼓楼区',1),
(4,'CU04','便利蜂北京分公司','郑采购','010-66660004','zheng@bianlifeng.com','北京市朝阳区',1);

-- 库存（含低库存、临期、冻结演示）
INSERT INTO `wms_stock` (`warehouse_id`,`area_id`,`location_id`,`goods_id`,`batch_no`,`quantity`,`frozen_qty`,`production_date`,`expiry_date`,`last_in_time`) VALUES
(1,1,1 ,1 ,'BAG-001', 320,  20, NULL, NULL, DATE_SUB(NOW(), INTERVAL 6 DAY)),
(1,1,2 ,1 ,'BAG-002', 180,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 5 DAY)),
(1,1,3 ,2 ,'BAG-003',  90,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 4 DAY)),
(1,1,4 ,3 ,'BAG-004',1450,  50, NULL, NULL, DATE_SUB(NOW(), INTERVAL 6 DAY)),
(1,1,5 ,4 ,'BAG-005', 260,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 3 DAY)),
(1,1,6 ,5 ,'BAG-006',  38,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 8 DAY)),
(1,1,7 ,6 ,'BAG-007',  22,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 9 DAY)),
(1,1,2 ,7 ,'BAG-008', 150,  0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 2 DAY)),
-- 临期演示：牛奶剩 11 天、酸奶剩 7 天、气泡水剩 120 天
(1,2,8 ,8 ,'MILK-01', 280,  60, DATE_SUB(CURDATE(), INTERVAL 10 DAY), DATE_ADD(CURDATE(), INTERVAL 11 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY)),
(1,2,9 ,9 ,'SODA-01', 520,   0, DATE_SUB(CURDATE(), INTERVAL 60 DAY), DATE_ADD(CURDATE(), INTERVAL 120 DAY), DATE_SUB(NOW(), INTERVAL 20 DAY)),
(1,2,10,10,'YOG-001', 180,  30, DATE_SUB(CURDATE(), INTERVAL 7 DAY),  DATE_ADD(CURDATE(), INTERVAL 7 DAY),  DATE_SUB(NOW(), INTERVAL 1 DAY)),
(1,1,4 ,11,'PAPER-1',2100,   0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 7 DAY)),
(2,4,12,1 ,'BAG-101', 210,   0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 5 DAY)),
(2,4,13,3 ,'BAG-102', 900,   0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 5 DAY)),
(2,4,14,11,'PAPER-2', 640,   0, NULL, NULL, DATE_SUB(NOW(), INTERVAL 4 DAY)),
(2,5,15,12,'DET-001', 140,  20, DATE_SUB(CURDATE(), INTERVAL 30 DAY), DATE_ADD(CURDATE(), INTERVAL 510 DAY), DATE_SUB(NOW(), INTERVAL 3 DAY));

-- 库存流水（近 7 天演示）
INSERT INTO `wms_stock_flow` (`biz_type`,`biz_order_no`,`warehouse_id`,`location_id`,`goods_id`,`batch_no`,`change_qty`,`before_qty`,`after_qty`,`operator`,`remark`,`create_time`) VALUES
('in' ,'RK202411150001',1,1 ,1 ,'BAG-001', 320,   0, 320,'keeper','采购入库', DATE_SUB(NOW(), INTERVAL 6 DAY)),
('in' ,'RK202411150002',1,4 ,3 ,'BAG-004',1450,   0,1450,'keeper','采购入库', DATE_SUB(NOW(), INTERVAL 6 DAY)),
('out','CK202411160001',1,1 ,1 ,'BAG-001', -50, 320, 270,'keeper','销售出库', DATE_SUB(NOW(), INTERVAL 5 DAY)),
('in' ,'RK202411170001',1,8 ,8 ,'MILK-01', 280,   0, 280,'keeper','采购入库', DATE_SUB(NOW(), INTERVAL 3 DAY)),
('out','CK202411180001',1,4 ,3 ,'BAG-004',-100,1450,1350,'keeper','销售出库', DATE_SUB(NOW(), INTERVAL 2 DAY)),
('in' ,'RK202411190001',1,3 ,2 ,'BAG-003',  90,   0,  90,'keeper','采购入库', DATE_SUB(NOW(), INTERVAL 1 DAY)),
('out','CK202411190002',1,2 ,1 ,'BAG-002', -40, 220, 180,'keeper','销售出库', DATE_SUB(NOW(), INTERVAL 1 DAY)),
('in' ,'RK202411190003',2,12,1 ,'BAG-004', 210,   0, 210,'admin' ,'华东补货',  NOW()),
('out','CK202411190004',2,13,3 ,'BAG-102',-100,1000, 900,'admin' ,'华东发货',  NOW());

-- 期初建账流水（保证 库存合计 == 流水累计；30 天前，不影响近 7 天趋势）
INSERT INTO `wms_stock_flow` (`biz_type`,`biz_order_no`,`warehouse_id`,`location_id`,`goods_id`,`batch_no`,`change_qty`,`before_qty`,`after_qty`,`operator`,`remark`,`create_time`) VALUES
('in','OPEN-0001',1,1 ,1 ,'BAG-001',  50,   0,  50,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0002',1,2 ,1 ,'BAG-002', 220,   0, 220,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0003',1,3 ,2 ,'BAG-003',   0,   0,   0,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0004',1,4 ,3 ,'BAG-004', 100,   0, 100,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0005',1,5 ,4 ,'BAG-005', 260,   0, 260,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0006',1,6 ,5 ,'BAG-006',  38,   0,  38,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0007',1,7 ,6 ,'BAG-007',  22,   0,  22,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0008',1,2 ,7 ,'BAG-008', 150,   0, 150,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0009',1,8 ,8 ,'MILK-01',   0,   0,   0,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0010',1,9 ,9 ,'SODA-01', 520,   0, 520,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0011',1,10,10,'YOG-001', 180,   0, 180,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0012',1,4 ,11,'PAPER-1',2100,   0,2100,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0013',2,12,1 ,'BAG-101',   0,   0,   0,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0014',2,13,3 ,'BAG-102',1000,   0,1000,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0015',2,14,11,'PAPER-2', 640,   0, 640,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY)),
('in','OPEN-0016',2,15,12,'DET-001', 140,   0, 140,'system','期初建账', DATE_SUB(NOW(), INTERVAL 30 DAY));
-- 草稿 / 待审核单据演示
INSERT INTO `wms_inbound_order` (`id`,`order_no`,`warehouse_id`,`supplier_id`,`order_type`,`status`,`total_qty`,`total_amount`,`creator`,`creator_id`,`source`,`remark`) VALUES
(1,'RK202411190005',1,1,'purchase',0,100,8900.00,'admin',1,'manual','待补货入库草稿'),
(2,'RK202411190006',1,3,'purchase',1,50,14950.00,'keeper',2,'manual','小家电采购待审核');

INSERT INTO `wms_inbound_detail` (`order_id`,`goods_id`,`location_id`,`batch_no`,`quantity`,`price`,`amount`,`production_date`,`expiry_date`) VALUES
(1,1,1 ,'B241201',100,89.00,8900.00,NULL,NULL),
(2,5,6 ,'B241125', 50,299.00,14950.00,NULL,NULL);

INSERT INTO `wms_outbound_order` (`id`,`order_no`,`warehouse_id`,`customer_id`,`order_type`,`status`,`total_qty`,`total_amount`,`creator`,`creator_id`,`source`,`remark`) VALUES
(1,'CK202411190005',1,1,'sale',1,60,8940.00,'keeper',2,'manual','京东华北订单待审核');

INSERT INTO `wms_outbound_detail` (`order_id`,`goods_id`,`location_id`,`batch_no`,`quantity`,`price`,`amount`) VALUES
(1,1,1,'BAG-001',60,149.00,8940.00);

-- 冻结单 + 盘点单 + 移库单 演示
INSERT INTO `wms_freeze_order` (`id`,`order_no`,`warehouse_id`,`location_id`,`goods_id`,`batch_no`,`freeze_qty`,`status`,`reason`,`creator`,`creator_id`) VALUES
(1,'DJ202411190001',1,1,1,'BAG-001',20,1,'客户退货待检','keeper',2),
(2,'DJ202411190002',1,8,8,'MILK-01',60,1,'临期品锁定','keeper',2),
(3,'DJ202411190003',1,10,10,'YOG-001',30,1,'质量抽检','keeper',2);

INSERT INTO `wms_check_order` (`id`,`order_no`,`warehouse_id`,`check_type`,`status`,`total_items`,`diff_items`,`creator`,`creator_id`,`checker`,`remark`) VALUES
(1,'PD202411190001',1,'partial',1,3,0,'keeper',2,NULL,'A区抽盘');

INSERT INTO `wms_check_detail` (`check_id`,`location_id`,`goods_id`,`batch_no`,`book_qty`,`actual_qty`,`diff_qty`) VALUES
(1,1 ,1 ,'BAG-001',320,NULL,NULL),
(1,3 ,2 ,'BAG-003', 90,NULL,NULL),
(1,4 ,3 ,'BAG-004',1450,NULL,NULL);

INSERT INTO `wms_transfer_order` (`id`,`order_no`,`warehouse_id`,`from_location_id`,`to_location_id`,`goods_id`,`batch_no`,`quantity`,`status`,`creator`,`creator_id`,`remark`) VALUES
(1,'YK202411190001',1,1,6,1,'BAG-001',50,0,'keeper',2,'A区上架到托盘区');

INSERT INTO `wms_stock_adjust` (`id`,`order_no`,`warehouse_id`,`location_id`,`goods_id`,`batch_no`,`adjust_type`,`before_qty`,`adjust_qty`,`after_qty`,`reason`,`status`,`creator`,`creator_id`) VALUES
(1,'TZ202411190001',1,7,6,'BAG-007','loss',22,2,20,'盘亏待审核：破损2台',0,'keeper',2);

-- AI 会话演示（空会话，登录后可直接续聊）
INSERT INTO `ai_session` (`session_id`,`user_id`,`username`,`title`,`model`,`message_count`,`status`) VALUES
('demo-session-0001',1,'admin','库存健康度盘点','deepseek-v4.1-flash',0,1);

-- =============================================================================
--  完成
-- =============================================================================
SELECT 'WMS schema ready' AS result;
