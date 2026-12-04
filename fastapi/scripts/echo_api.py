"""本地测试用的极小 HTTP 服务（验证 L2-b HTTP 工具用，不参与业务）。

启动：.venv\\Scripts\\python.exe -m uvicorn scripts.echo_api:app --port 8100
接口：
  GET  /api/stock?sku=G10001&warehouse=WH01  → 模拟外部 ERP 的库存查询
  GET  /api/supplier/{code}                  → 模拟外部 SRM 的供应商档案
  POST /api/quote                            → 模拟外部物流报价（body 里带参数）
"""

from __future__ import annotations

from fastapi import FastAPI, Request

app = FastAPI(title="echo-api-for-http-tool-demo")

_STOCK = {
    "G10001": {"sku": "G10001", "name": "无线蓝牙耳机", "onHand": 300, "available": 280},
    "G20002": {"sku": "G20002", "name": "空气炸锅", "onHand": 20, "available": 20},
}


@app.get("/api/stock")
def stock(sku: str = "", warehouse: str = "") -> dict:
    item = _STOCK.get(sku)
    if not item:
        return {"code": 404, "message": f"外部 ERP 没有 {sku} 这个 SKU", "data": None}
    return {"code": 0, "message": "ok", "data": {**item, "warehouse": warehouse or "WH01", "source": "ext-erp"}}


@app.get("/api/supplier/{code}")
def supplier(code: str) -> dict:
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "supplierCode": code,
            "supplierName": "深圳市顺达供应链有限公司",
            "contact": "王经理",
            "phone": "0755-88886666",
            "level": "A",
            "source": "ext-srm",
        },
    }


@app.post("/api/quote")
async def quote(request: Request) -> dict:
    body = await request.json()
    weight = float(body.get("weight") or 0)
    city = body.get("city") or "上海"
    return {
        "code": 0,
        "message": "ok",
        "data": {"city": city, "weight": weight, "fee": round(12 + weight * 1.6, 2), "etaDays": 2, "source": "ext-tms"},
    }
