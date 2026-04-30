"""
CyberChange Manager — FastAPI application entry point.

Startup sequence:
  1. Load .env configuration
  2. Create database tables
  3. Seed default admin user (if not present)
  4. Mount API routers
  5. Serve frontend static files
  6. Start background email reminder scheduler
"""
import json
import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger("main")

# Local imports (must come after load_dotenv so env vars are available)
from database import engine, get_db, Base
from models import User, ChangeRequest  # noqa: F401 — imported so Base sees all tables
from auth import hash_password, verify_password, create_access_token, get_current_user
from schemas import LoginRequest, TokenResponse, UserOut, AIAnalysisRequest, AIAnalysisResponse

from routers import users, changes, approvals, dashboard
from services.scheduler import start_scheduler, stop_scheduler


# ── Lifespan (startup / shutdown) ────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all tables
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialised")

    # Seed default admin
    _seed_admin()

    # Start background reminder scheduler
    start_scheduler()

    yield  # Application runs here

    stop_scheduler()


def _seed_admin():
    """Create the default admin account on first run if it doesn't exist."""
    from database import SessionLocal
    db = SessionLocal()
    try:
        admin_email = os.getenv("ADMIN_EMAIL", "admin@changeman.local")
        existing = db.query(User).filter(User.email == admin_email).first()
        if not existing:
            admin = User(
                name=os.getenv("ADMIN_NAME", "System Administrator"),
                email=admin_email,
                password_hash=hash_password(os.getenv("ADMIN_PASSWORD", "Admin@123456")),
                role="Admin",
                department=os.getenv("ADMIN_DEPARTMENT", "IT Security"),
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.info("Default admin account created: %s", admin_email)
        else:
            logger.info("Admin account already exists: %s", admin_email)
    finally:
        db.close()


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="CyberChange Manager",
    description="Cybersecurity Change Management & CAB Approval Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Auth endpoints ────────────────────────────────────────────────────────────

@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate and return a JWT access token."""
    user = db.query(User).filter(
        User.email == payload.email,
        User.is_active == True,
    ).first()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user's profile."""
    return current_user


# ── AI analysis (standalone endpoint) ────────────────────────────────────────

@app.post("/api/ai/analyze", response_model=AIAnalysisResponse)
def analyze(
    payload: AIAnalysisRequest,
    _: User = Depends(get_current_user),
):
    """Analyse a change request description with Claude before saving."""
    from services.ai_service import analyze_change_request
    result = analyze_change_request(payload.title, payload.description, payload.risk_level)
    return AIAnalysisResponse(
        suggested_classification=result.get("suggested_classification", "Standard"),
        reasoning=result.get("reasoning", ""),
        risk_flags=result.get("risk_flags", []),
    )


# ── Domain routers ────────────────────────────────────────────────────────────

app.include_router(users.router)
app.include_router(changes.router)
app.include_router(approvals.router)
app.include_router(dashboard.router)


# ── Static frontend ───────────────────────────────────────────────────────────

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        """Serve the SPA index for all non-API routes."""
        index = os.path.join(FRONTEND_DIR, "index.html")
        if os.path.exists(index):
            return FileResponse(index)
        return {"detail": "Frontend not found"}
else:
    logger.warning("Frontend directory not found at %s — UI will not be served", FRONTEND_DIR)


# ── Dev entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
