import os
import shutil

# 项目根目录临时路径
root = "dispatch-system"

# 先删除旧文件夹/压缩包（如果有）
if os.path.exists(root):
    shutil.rmtree(root)
if os.path.exists(root + ".zip"):
    os.remove(root + ".zip")

# 创建文件夹结构
os.makedirs(os.path.join(root, "app/models"), exist_ok=True)
os.makedirs(os.path.join(root, "app/services"), exist_ok=True)
os.makedirs(os.path.join(root, "app/api"), exist_ok=True)
os.makedirs(os.path.join(root, "frontend/admin"), exist_ok=True)
os.makedirs(os.path.join(root, "frontend/driver"), exist_ok=True)

# --------------------
# 文件内容字典 {路径: 内容}
files = {
    # 根目录
    os.path.join(root, "requirements.txt"): """fastapi
uvicorn
sqlalchemy
pydantic
""",
    os.path.join(root, "render.yaml"): """services:
  - type: web
    name: dispatch-system
    env: python
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
""",
    # app
    os.path.join(root, "app/database.py"): """from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "sqlite:///./dispatch.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()
""",
    os.path.join(root, "app/init_db.py"): """from app.database import SessionLocal, Base, engine
from app.models.user import User

# 创建表
Base.metadata.create_all(bind=engine)

db = SessionLocal()

# 默认账号
admin = User(username="admin", password="Admin123!", role="ADMIN")
driver = User(username="driver01", password="Driver123!", role="DRIVER")
db.add(admin)
db.add(driver)
db.commit()
db.close()

print("数据库初始化完成，默认账号已创建！")
""",
    os.path.join(root, "app/main.py"): """from fastapi import FastAPI
from app.api import auth, admin, driver

app = FastAPI(title="Dispatch System API")
app.include_router(auth.router, prefix="/auth", tags=["Auth"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])
app.include_router(driver.router, prefix="/driver", tags=["Driver"])
""",
    # models
    os.path.join(root, "app/models/user.py"): """from sqlalchemy import Column, Integer, String
from app.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)  # ADMIN / DRIVER
""",
    os.path.join(root, "app/models/order.py"): """from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime
from datetime import datetime
from app.database import Base

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    pickup = Column(String(255), nullable=False)
    dropoff = Column(String(255), nullable=False)
    service_time = Column(DateTime, nullable=False)
    cost_price = Column(Float, nullable=False)
    cost_currency = Column(String(5), default="USD")
    driver_price = Column(Float, nullable=False)
    driver_currency = Column(String(5), default="USD")
    profit = Column(Float, default=0)
    status = Column(String(20), default="CREATED")  # CREATED / ASSIGNED / COMPLETED
    driver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_by = Column(String(50), nullable=True)
    assigned_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
""",
    os.path.join(root, "app/models/settlement.py"): """from sqlalchemy import Column, Integer, Float, String, ForeignKey, DateTime
from datetime import datetime
from app.database import Base

class Settlement(Base):
    __tablename__ = "settlements"
    id = Column(Integer, primary_key=True)
    driver_id = Column(Integer, ForeignKey("users.id"))
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    total_amount = Column(Float, nullable=False)
    status = Column(String(20), default="GENERATED")  # GENERATED / PAID
    generated_at = Column(DateTime, default=datetime.now)
    paid_at = Column(DateTime, nullable=True)
    paid_by = Column(String(50), nullable=True)

class SettlementItem(Base):
    __tablename__ = "settlement_items"
    id = Column(Integer, primary_key=True)
    settlement_id = Column(Integer, ForeignKey("settlements.id"))
    order_id = Column(Integer, ForeignKey("orders.id"))
    order_amount = Column(Float)
""",
    # services
    os.path.join(root, "app/services/dispatch.py"): """from datetime import datetime

def assign_order(order, driver_id, assigned_by):
    if order.status != "CREATED":
        raise Exception("订单状态不允许派单")
    order.driver_id = driver_id
    order.status = "ASSIGNED"
    order.assigned_by = assigned_by
    order.assigned_at = datetime.now()
    order.profit = order.driver_price - order.cost_price
    return order
""",
    os.path.join(root, "app/services/settlement.py"): """from datetime import datetime, timedelta
from app.database import SessionLocal
from app.models.order import Order
from app.models.user import User
from app.models.settlement import Settlement, SettlementItem

def generate_weekly_settlements():
    db = SessionLocal()
    today = datetime.today()
    start = today - timedelta(days=today.weekday() + 7)
    end = start + timedelta(days=6, hours=23, minutes=59)
    
    drivers = db.query(User).filter(User.role=="DRIVER").all()
    for driver in drivers:
        orders = db.query(Order).filter(
            Order.driver_id==driver.id,
            Order.status=="COMPLETED",
            Order.completed_at>=start,
            Order.completed_at<=end
        ).all()
        if not orders:
            continue
        total = sum(o.driver_price for o in orders)
        settlement = Settlement(
            driver_id=driver.id,
            period_start=start,
            period_end=end,
            total_amount=total
        )
        db.add(settlement)
        db.commit()
        for o in orders:
            item = SettlementItem(
                settlement_id=settlement.id,
                order_id=o.id,
                order_amount=o.driver_price
            )
            db.add(item)
        db.commit()
""",
    # frontend
    os.path.join(root, "frontend/admin/orders.html"): """<h1>管理端订单列表</h1>
<table border="1">
<thead>
<tr><th>订单ID</th><th>司机ID</th><th>状态</th><th>利润</th></tr>
</thead>
<tbody id="order-table"></tbody>
</table>
<script>
async function loadOrders(){
  const res = await fetch("http://127.0.0.1:8000/admin/orders");
  const data = await res.json();
  const tbody = document.getElementById("order-table");
  tbody.innerHTML = "";
  data.forEach(o=>{
    tbody.innerHTML += `<tr>
      <td>${o.id}</td><td>${o.driver_id}</td><td>${o.status}</td><td>${o.profit}</td>
    </tr>`;
  });
}
loadOrders();
</script>
""",
    os.path.join(root, "frontend/admin/settlements.html"): """<h1>管理端结算列表</h1>
<table border="1">
<thead>
<tr><th>结算ID</th><th>司机ID</th><th>金额</th><th>状态</th></tr>
</thead>
<tbody id="settlement-table"></tbody>
</table>
<script>
async function loadSettlements(){
  const res = await fetch("http://127.0.0.1:8000/admin/settlements");
  const data = await res.json();
  const tbody = document.getElementById("settlement-table");
  tbody.innerHTML = "";
  data.forEach(s=>{
    tbody.innerHTML += `<tr>
      <td>${s.id}</td><td>${s.driver_id}</td><td>${s.total_amount}</td><td>${s.status}</td>
    </tr>`;
  });
}
loadSettlements();
</script>
""",
    os.path.join(root, "frontend/driver/orders.html"): """<h1>司机端订单列表</h1>
<table border="1">
<thead>
<tr><th>订单ID</th><th>起点</th><th>终点</th><th>价格</th><th>状态</th></tr>
</thead>
<tbody id="driver-order-table"></tbody>
</table>
<script>
async function loadDriverOrders(){
  const res = await fetch("http://127.0.0.1:8000/driver/orders");
  const data = await res.json();
  const tbody = document.getElementById("driver-order-table");
  tbody.innerHTML = "";
  data.forEach(o=>{
    tbody.innerHTML += `<tr>
      <td>${o.id}</td><td>${o.pickup}</td><td>${o.dropoff}</td><td>${o.driver_price}</td><td>${o.status}</td>
    </tr>`;
  });
}
loadDriverOrders();
</script>
""",
}

# 写入文件
for path, content in files.items():
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

# 压缩整个文件夹
shutil.make_archive(root, 'zip', root)
print("dispatch-system.zip 已生成，包含完整项目文件！")