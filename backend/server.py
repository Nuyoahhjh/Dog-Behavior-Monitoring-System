from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import os
import uvicorn
from database import get_alerts, init_db

app = FastAPI(title="狗狗监控后台")

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALERTS_DIR = os.path.join(BASE_DIR, 'data', 'alerts')
STATIC_DIR = os.path.join(BASE_DIR, 'static')

# 确保目录存在
if not os.path.exists(ALERTS_DIR):
    os.makedirs(ALERTS_DIR)
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR)

# 1. API 路由
@app.on_event("startup")
def startup():
    init_db()

@app.get("/api/alerts")
def list_alerts(limit: int = 50, start_date: str = None, end_date: str = None):
    return get_alerts(limit, start_date, end_date)

# 2. 报警图片服务
app.mount("/images", StaticFiles(directory=ALERTS_DIR), name="images")

# 3. 静态文件托管 (SPA)
# 注意：这必须放在所有 API 路由之后，作为兜底
# html=True 表示访问 / 时自动查找 index.html
import mimetypes
mimetypes.init()
mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('text/css', '.css')

app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)
