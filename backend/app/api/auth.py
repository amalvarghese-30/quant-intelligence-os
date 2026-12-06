"""Authentication & User Preferences API."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.models.paper_trading import AccountLedger, RiskConfig, VirtualAccount
from app.models.user import AuditLog, User, Watchlist, WatchlistItem

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = ""
    preferred_currency: str = "INR"


class LoginRequest(BaseModel):
    username_or_email: str
    password: str


class PreferencesRequest(BaseModel):
    ui_mode: str | None = None
    preferred_currency: str | None = None
    timezone: str | None = None


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(req: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(
        select(User).where((User.email == req.email) | (User.username == req.username))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email or username already registered.")

    user = User(
        email=req.email,
        username=req.username,
        hashed_password=hash_password(req.password),
        full_name=req.full_name,
        preferred_currency=req.preferred_currency if req.preferred_currency in ("INR", "USD") else "INR",
    )
    db.add(user)
    await db.flush()

    # Create default ₹1,00,000 Paper Trading account & default Watchlist immediately
    default_acc = VirtualAccount(
        user_id=user.id,
        name="Default Paper Portfolio",
        description="Initial ₹1,00,000 virtual capital account",
        currency=user.preferred_currency,
        initial_capital=100000.0,
        available_balance=100000.0,
    )
    db.add(default_acc)
    await db.flush()
    db.add(RiskConfig(account_id=default_acc.id))
    db.add(AccountLedger(
        account_id=default_acc.id,
        tx_type="INITIAL",
        amount=100000.0,
        balance_after=100000.0,
        note="Initial virtual capital allocation",
    ))

    wl = Watchlist(user_id=user.id, name="Core Watchlist", description="Default market watchlist")
    db.add(wl)
    await db.flush()
    for sym in ("NIFTY50", "BANKNIFTY", "WTI", "BRENT", "MCX_CRUDEOIL", "GOLD", "USDINR", "SP500"):
        db.add(WatchlistItem(watchlist_id=wl.id, symbol=sym))

    db.add(AuditLog(
        user_id=user.id,
        action="USER_REGISTER",
        resource="user",
        ip_address=request.client.host if request.client else "",
    ))
    await db.commit()

    token = create_access_token(str(user.id))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "full_name": user.full_name,
            "ui_mode": user.ui_mode,
            "preferred_currency": user.preferred_currency,
            "timezone": user.timezone,
        },
    }


@router.post("/login")
async def login(req: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(User).where(
            (User.email == req.username_or_email) | (User.username == req.username_or_email)
        )
    )
    user = res.scalar_one_or_none()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    db.add(AuditLog(
        user_id=user.id,
        action="USER_LOGIN",
        resource="auth",
        ip_address=request.client.host if request.client else "",
    ))
    await db.commit()

    token = create_access_token(str(user.id))
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "full_name": user.full_name,
            "ui_mode": user.ui_mode,
            "preferred_currency": user.preferred_currency,
            "timezone": user.timezone,
        },
    }


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "ui_mode": user.ui_mode,
        "preferred_currency": user.preferred_currency,
        "timezone": user.timezone,
    }


@router.patch("/preferences")
async def update_preferences(
    req: PreferencesRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if req.ui_mode in ("beginner", "advanced"):
        user.ui_mode = req.ui_mode
    if req.preferred_currency in ("INR", "USD"):
        user.preferred_currency = req.preferred_currency
    if req.timezone:
        user.timezone = req.timezone
    await db.commit()
    return {"status": "updated", "ui_mode": user.ui_mode, "preferred_currency": user.preferred_currency, "timezone": user.timezone}
