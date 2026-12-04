package com.wms.wms.support;

import java.math.BigDecimal;

/** BigDecimal / Map 取值的空安全工具。 */
public final class Nums {

    private Nums() {
    }

    public static BigDecimal nz(BigDecimal v) {
        return v == null ? BigDecimal.ZERO : v;
    }

    /** 金额/数量的可读文本（260.00 -> 260）。 */
    public static String text(BigDecimal v) {
        return nz(v).stripTrailingZeros().toPlainString();
    }

    /** 把 SQL 聚合结果（BigDecimal/Long/Integer/String）转成 BigDecimal。 */
    public static BigDecimal dec(Object v) {
        if (v == null) {
            return BigDecimal.ZERO;
        }
        if (v instanceof BigDecimal b) {
            return b;
        }
        if (v instanceof Number n) {
            return new BigDecimal(n.toString());
        }
        try {
            return new BigDecimal(v.toString());
        } catch (NumberFormatException e) {
            return BigDecimal.ZERO;
        }
    }

    public static long lon(Object v) {
        if (v == null) {
            return 0L;
        }
        if (v instanceof Number n) {
            return n.longValue();
        }
        try {
            return Long.parseLong(v.toString());
        } catch (NumberFormatException e) {
            return 0L;
        }
    }

    public static int integer(Object v) {
        return (int) lon(v);
    }
}
