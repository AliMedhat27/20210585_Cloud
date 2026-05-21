from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.database import Base, engine, SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.inventory import InventoryItem
from app.models import user, inventory as inv_model, order, stock_log  # noqa: F401
from app.routers import auth, inventory, orders, analytics

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def seed_demo_data() -> None:
    """Create demo users and sample inventory for easy local testing."""
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.email == "admin@warehouse.com").first():
            db.add(User(
                full_name="Demo Admin",
                email="admin@warehouse.com",
                hashed_password=hash_password("admin12345"),
                role=UserRole.admin,
            ))
        if not db.query(User).filter(User.email == "manager@warehouse.com").first():
            db.add(User(
                full_name="Demo Manager",
                email="manager@warehouse.com",
                hashed_password=hash_password("manager12345"),
                role=UserRole.manager,
            ))
        if db.query(InventoryItem).count() == 0:
            db.add_all([
                InventoryItem(sku="WH-001", name="Industrial Motor", category="Machines", quantity=45, unit_price=1200, warehouse_location="A-01", low_stock_threshold=20),
                InventoryItem(sku="WH-002", name="Steel Cables", category="Materials", quantity=12, unit_price=150, warehouse_location="B-04", low_stock_threshold=20),
                InventoryItem(sku="WH-003", name="Forklift Battery", category="Equipment", quantity=67, unit_price=800, warehouse_location="C-02", low_stock_threshold=20),
            ])
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_demo_data()
    yield


app = FastAPI(
    title="Smart Warehouse & Logistics API",
    description="Cloud-Native Warehouse Management System — Cloud Computing Project",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(inventory.router)
app.include_router(orders.router)
app.include_router(analytics.router)

if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")


@app.get("/", tags=["Frontend"])
def open_frontend():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"status": "ok", "message": "Frontend folder not found"}


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "Smart Warehouse API", "version": "1.0.0"}
