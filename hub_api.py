"""
Startup Hub backend (FastAPI + SQLite, no extra dependencies).

Run:   uvicorn main:app --reload
Docs:  http://127.0.0.1:8001/docs

Put your HTML files (login.html, founders.html, companies.html, ...) in a
folder called "static" next to this file. They are served from the same
address as the API, so no CORS setup is needed.

Set these environment variables before going live:
    SECRET_KEY   long random string used to sign login tokens
    ADMIN_KEY    secret you send in the X-Admin-Key header to verify companies
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production").encode()
ADMIN_KEY = os.environ.get("ADMIN_KEY", "")
DB_PATH = os.environ.get("DB_PATH", "hub.db")
TOKEN_LIFETIME = 60 * 60 * 8  # 8 hours

app = FastAPI(title="Startup Hub API")


# ---------------------------------------------------------------- database
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('founder','investor'))
            );
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER UNIQUE NOT NULL REFERENCES users(id),
                name TEXT NOT NULL,
                sector TEXT,
                contact_email TEXT NOT NULL,
                revenue REAL NOT NULL,
                profit REAL NOT NULL,
                assets REAL NOT NULL,
                liabilities REAL NOT NULL,
                about TEXT,
                reg_number TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                updated_at INTEGER NOT NULL
            );
            """
        )


init_db()


# ---------------------------------------------------------------- security
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    test = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return hmac.compare_digest(test.hex(), digest)


def make_token(user_id: int, role: str) -> str:
    payload = json.dumps({"uid": user_id, "role": role, "exp": int(time.time()) + TOKEN_LIFETIME})
    body = base64.urlsafe_b64encode(payload.encode()).decode()
    sig = hmac.new(SECRET_KEY, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_token(token: str) -> dict:
    try:
        body, sig = token.split(".", 1)
        good = hmac.new(SECRET_KEY, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise ValueError("bad signature")
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
        if data["exp"] < time.time():
            raise ValueError("expired")
        return data
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired login. Please log in again.")


def current_user(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please log in.")
    return read_token(authorization[7:])


def founder_only(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "founder":
        raise HTTPException(status_code=403, detail="Founders only.")
    return user


def admin_only(x_admin_key: Optional[str] = Header(None)):
    if not ADMIN_KEY or not x_admin_key or not hmac.compare_digest(x_admin_key, ADMIN_KEY):
        raise HTTPException(status_code=403, detail="Admin access required.")


# ---------------------------------------------------------------- schemas
class RegisterIn(BaseModel):
    email: str = Field(pattern=r"^\S+@\S+\.\S+$")
    password: str = Field(min_length=8)
    role: Literal["founder", "investor"]


class LoginIn(BaseModel):
    email: str
    password: str


class CompanyIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sector: str = Field(default="", max_length=80)
    contact_email: str = Field(pattern=r"^\S+@\S+\.\S+$")
    revenue: float = Field(gt=0)
    profit: float
    assets: float = Field(gt=0)
    liabilities: float = Field(ge=0)
    about: str = Field(default="", max_length=400)
    reg_number: str = Field(default="", max_length=40)  # CAC registration number
    consent: bool  # founder agrees data is shown to investors


class StatusIn(BaseModel):
    status: Literal["pending", "verified", "rejected"]


def company_out(row: sqlite3.Row, include_status: bool = False) -> dict:
    out = {
        "id": row["id"],
        "name": row["name"],
        "sector": row["sector"],
        "contact_email": row["contact_email"],
        "revenue": row["revenue"],
        "profit": row["profit"],
        "assets": row["assets"],
        "liabilities": row["liabilities"],
        "about": row["about"],
        "net_profit_margin": round(row["profit"] / row["revenue"] * 100, 2),
        "debt_to_asset_ratio": round(row["liabilities"] / row["assets"] * 100, 2),
    }
    if include_status:
        out["status"] = row["status"]
        out["reg_number"] = row["reg_number"]
    return out


# ---------------------------------------------------------------- auth routes
@app.post("/api/auth/register")
def register(data: RegisterIn):
    email = data.email.lower()
    try:
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?)",
                (email, hash_password(data.password), data.role),
            )
            uid = cur.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    return {"token": make_token(uid, data.role), "role": data.role}


@app.post("/api/auth/login")
def login(data: LoginIn):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (data.email.lower(),)).fetchone()
    if not row or not check_password(data.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    return {"token": make_token(row["id"], row["role"]), "role": row["role"]}


# ---------------------------------------------------------------- founder routes
@app.get("/api/company/me")
def my_company(user: dict = Depends(founder_only)):
    with db() as conn:
        row = conn.execute("SELECT * FROM companies WHERE owner_id = ?", (user["uid"],)).fetchone()
    return company_out(row, include_status=True) if row else None


@app.put("/api/company/me")
def save_company(data: CompanyIn, user: dict = Depends(founder_only)):
    if not data.consent:
        raise HTTPException(status_code=422, detail="You must agree that investors can see this data.")
    values = (
        data.name.strip(), data.sector.strip(), data.contact_email.lower(),
        data.revenue, data.profit, data.assets, data.liabilities,
        data.about.strip(), data.reg_number.strip(), int(time.time()),
    )
    with db() as conn:
        exists = conn.execute("SELECT id FROM companies WHERE owner_id = ?", (user["uid"],)).fetchone()
        if exists:
            # any edit sends the company back to "pending" so figures get re-checked
            conn.execute(
                """UPDATE companies SET name=?, sector=?, contact_email=?, revenue=?, profit=?,
                   assets=?, liabilities=?, about=?, reg_number=?, updated_at=?, status='pending'
                   WHERE owner_id=?""",
                values + (user["uid"],),
            )
        else:
            conn.execute(
                """INSERT INTO companies (name, sector, contact_email, revenue, profit, assets,
                   liabilities, about, reg_number, updated_at, owner_id)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                values + (user["uid"],),
            )
        row = conn.execute("SELECT * FROM companies WHERE owner_id = ?", (user["uid"],)).fetchone()
    return company_out(row, include_status=True)


# ---------------------------------------------------------------- investor routes
@app.get("/api/companies")
def list_companies(user:dict =
Depends(current_user)):
    with db() as conn:
        rows = conn.execute(
          "SELECT * FROM companies ORDER BY updated_at DESC"
       ).fetchall()
    return [company_out(r,include_status=True) for r in rows]    
# ---------------------------------------------------------------- admin routes
@app.get("/api/admin/companies", dependencies=[Depends(admin_only)])
def admin_list(status: str = "pending"):
    with db() as conn:
        rows = conn.execute("SELECT * FROM companies WHERE status = ?", (status,)).fetchall()
    return [company_out(r, include_status=True) for r in rows]


@app.post("/api/admin/companies/{company_id}/status", dependencies=[Depends(admin_only)])
def admin_set_status(company_id: int, data: StatusIn):
    with db() as conn:
        cur = conn.execute("UPDATE companies SET status = ? WHERE id = ?", (data.status, company_id))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Company not found.")
    return {"id": company_id, "status": data.status}


# ---------------------------------------------------------------- static pages
os.makedirs("static", exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
