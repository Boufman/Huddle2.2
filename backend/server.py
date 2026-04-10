from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, status, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import re
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from pathlib import Path
from pydantic import BaseModel, EmailStr
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import jwt
from io import BytesIO
import base64
import asyncio

# ── Standards ────────────────────────────────────────────────────────────────
from standards import (
    ASNZS3760_DEVICE_TYPES, ASNZS3551_TESTS,
    INDUSTRY_CATEGORIES, ESA615_FIELD_MAP
)

# ── OCR ──────────────────────────────────────────────────────────────────────
from PIL import Image

try:
    from pyzbar.pyzbar import decode as decode_barcode
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

# ── PDF ───────────────────────────────────────────────────────────────────────
try:
    from pdf_builder import build_debrief_pdf
    PDF_BUILDER_AVAILABLE = True
except ImportError:
    PDF_BUILDER_AVAILABLE = False

# ── QR ────────────────────────────────────────────────────────────────────────
try:
    import qrcode
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False

# ─────────────────────────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# FIX #3: Use .get() with a clear error instead of bare os.environ[] which
# raises an unhandled KeyError and produces a cryptic crash on Railway.
_mongo_url = os.environ.get("MONGO_URL")
if not _mongo_url:
    import sys
    print(
        "\n" + "=" * 70 +
        "\nCRITICAL: MONGO_URL environment variable is not set.\n"
        "Set it in Railway > Variables, or in backend/.env for local dev.\n"
        "Example: MONGO_URL=mongodb://localhost:27017\n" +
        "=" * 70 + "\n",
        file=sys.stderr,
    )
    sys.exit(1)

_db_name = os.environ.get("DB_NAME", "huddle")
client = AsyncIOMotorClient(_mongo_url)
db = client[_db_name]

# Detect environment — used to gate the seed endpoint below
ENV = os.environ.get("ENV", "development")
IS_PRODUCTION = ENV == "production"

JWT_SECRET    = os.environ.get("JWT_SECRET", "huddle-secret-key-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

SMTP_HOST     = os.environ.get("SMTP_HOST", "")
SMTP_PORT     = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER     = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM     = os.environ.get("SMTP_FROM", SMTP_USER)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Huddle API starting up")
    yield
    client.close()
    logger.info("Huddle API shut down")

app = FastAPI(title="Huddle API", description="FSE Debrief Tool API — v2.3", lifespan=lifespan)
api_router = APIRouter(prefix="/api")
security = HTTPBearer()


# ══════════════════════════════════════════════════════════════════════════════
# UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def now_iso_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def parse_iso_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# ══════════════════════════════════════════════════════════════════════════════
# MODELS
# ══════════════════════════════════════════════════════════════════════════════

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    organization: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    organization: Optional[str] = None
    is_pro: bool = False
    wo_count: int = 0
    time_saved_minutes: float = 0
    created_at: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class ComplianceCheck(BaseModel):
    electrical_safety: bool = False
    performance_verification: bool = False
    calibration: bool = False
    visual_inspection: bool = False
    parts_traceability: bool = False
    risk_assessment: bool = False
    documentation: bool = False

class WorkOrderCreate(BaseModel):
    wo_id: str
    serial_number: str
    asset_id: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    location: Optional[str] = None
    problem_description: Optional[str] = None
    work_performed: Optional[str] = None
    parts_used: Optional[List[str]] = []
    risk_level: str = "Low"
    compliance: ComplianceCheck = ComplianceCheck()
    readings: Optional[Dict[str, Any]] = {}
    technician_notes: Optional[str] = None
    status: str = "draft"
    # New v2.2 fields
    photo_ids: Optional[List[str]] = []
    voice_note_id: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    duration_seconds: Optional[int] = None
    # v2: Standards & industry
    industry: Optional[str] = None          # biomedical | test_and_tag | hvac | plumbing | electrical
    standard: Optional[str] = None          # AS/NZS 3551 | AS/NZS 3760
    device_type: Optional[str] = None       # class1 | class2 | extension_lead | epod etc
    test_readings: Optional[Dict[str, Any]] = {}   # structured readings keyed by test key
    overall_result: Optional[str] = None    # PASS | FAIL
    # v2: offline sync
    offline_id: Optional[str] = None        # client-generated UUID when created offline
    synced_at: Optional[str] = None

class WorkOrderResponse(BaseModel):
    id: str
    user_id: str
    wo_id: str
    serial_number: str
    asset_id: Optional[str] = None
    model: Optional[str] = None
    manufacturer: Optional[str] = None
    location: Optional[str] = None
    problem_description: Optional[str] = None
    work_performed: Optional[str] = None
    parts_used: List[str] = []
    risk_level: str
    compliance: ComplianceCheck
    readings: Dict[str, Any] = {}
    technician_notes: Optional[str] = None
    status: str
    created_at: str
    updated_at: str
    fsm_payload: Optional[Dict[str, Any]] = None
    photo_ids: List[str] = []
    voice_note_id: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    duration_seconds: Optional[int] = None
    # v2: Standards & industry
    industry: Optional[str] = None          # biomedical | test_and_tag | hvac | plumbing | electrical
    standard: Optional[str] = None          # AS/NZS 3551 | AS/NZS 3760
    device_type: Optional[str] = None       # class1 | class2 | extension_lead | epod etc
    test_readings: Optional[Dict[str, Any]] = {}   # structured readings keyed by test key
    overall_result: Optional[str] = None    # PASS | FAIL
    # v2: offline sync
    offline_id: Optional[str] = None        # client-generated UUID when created offline
    synced_at: Optional[str] = None
    customer_signed: bool = False
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    industry: Optional[str] = None
    standard: Optional[str] = None
    device_type: Optional[str] = None
    test_readings: Dict[str, Any] = {}
    overall_result: Optional[str] = None
    offline_id: Optional[str] = None
    synced_at: Optional[str] = None

class OCRResult(BaseModel):
    raw_text: str
    barcodes: List[Dict[str, str]] = []
    extracted_fields: Dict[str, str] = {}
    engine_used: str
    confidence: float = 0.0

class SmartFillSuggestion(BaseModel):
    field: str
    value: str
    confidence: float
    source: str

class ExportRequest(BaseModel):
    work_order_ids: List[str]
    format: str = "json"
    target_system: str = "native"

class SignatureRequest(BaseModel):
    work_order_id: str
    signature_data: str
    customer_name: str
    customer_email: Optional[EmailStr] = None

class EmailRequest(BaseModel):
    work_order_id: str
    recipient_email: EmailStr
    include_pdf: bool = True
    message: Optional[str] = None

class TimerStartRequest(BaseModel):
    work_order_id: Optional[str] = None

class VoiceTranscribeResult(BaseModel):
    transcript: str
    extracted_fields: Dict[str, str] = {}
    confidence: float = 0.0


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

def create_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"id": user_id}, {"_id": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ══════════════════════════════════════════════════════════════════════════════
# OCR
# ══════════════════════════════════════════════════════════════════════════════

def _extract_fields_from_text(text: str) -> Dict[str, str]:
    """
    Heuristic field extraction from OCR text.
    Looks for common label patterns found on biomedical equipment stickers.
    """
    fields: Dict[str, str] = {}
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    wo_patterns = [
        r"WO[:\s#\-]*([A-Z0-9\-]{4,20})",
        r"Work\s*Order[:\s#]*([A-Z0-9\-]{4,20})",
        r"JOB[:\s#]*([A-Z0-9\-]{4,20})",
    ]
    sn_patterns = [
        r"S/?N[:\s]*([A-Z0-9\-]{4,30})",
        r"Serial[:\s#]*([A-Z0-9\-]{4,30})",
        r"SER\.?\s*NO\.?[:\s]*([A-Z0-9\-]{4,30})",
    ]
    asset_patterns = [
        r"ASSET[:\s#]*([A-Z0-9\-]{3,20})",
        r"EQ[:\s#]*([0-9]{4,10})",
        r"TAG[:\s#]*([A-Z0-9\-]{3,15})",
    ]
    model_patterns = [
        r"MODEL[:\s]*([A-Z0-9\s\-\.]{3,30})",
        r"MOD[:\s]*([A-Z0-9\s\-\.]{3,20})",
        r"TYPE[:\s]*([A-Z0-9\s\-\.]{3,20})",
    ]
    mfr_patterns = [
        r"MFR[:\s]*([A-Za-z0-9\s]{3,30})",
        r"MANUFACTURER[:\s]*([A-Za-z0-9\s]{3,30})",
        r"MADE\s*BY[:\s]*([A-Za-z0-9\s]{3,25})",
    ]

    full = " ".join(lines)

    def first_match(pats, src):
        for p in pats:
            m = re.search(p, src, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        return None

    wo    = first_match(wo_patterns, full)
    sn    = first_match(sn_patterns, full)
    asset = first_match(asset_patterns, full)
    model = first_match(model_patterns, full)
    mfr   = first_match(mfr_patterns, full)

    if wo:    fields["wo_id"]         = wo
    if sn:    fields["serial_number"] = sn
    if asset: fields["asset_id"]      = asset
    if model: fields["model"]         = model.rstrip()
    if mfr:   fields["manufacturer"]  = mfr.rstrip()

    # Fallback: if no fields matched and the raw text looks like a plain
    # barcode value (single token, no spaces, 4-40 chars), treat it as a
    # serial number. Covers bare Code-128/QR codes that encode just an
    # asset/serial ID with no key=value labels.
    if not fields:
        stripped = text.strip()
        if stripped and " " not in stripped and 4 <= len(stripped) <= 40:
            fields["serial_number"] = stripped

    return fields
    
    def first_match(pats, src):
        for p in pats:
            m = re.search(p, src, re.IGNORECASE)
            if m:
                return m.group(1).strip()
        return None

    wo    = first_match(wo_patterns, full)
    sn    = first_match(sn_patterns, full)
    asset = first_match(asset_patterns, full)
    model = first_match(model_patterns, full)
    mfr   = first_match(mfr_patterns, full)

    if wo:    fields["wo_id"]        = wo
    if sn:    fields["serial_number"] = sn
    if asset: fields["asset_id"]     = asset
    if model: fields["model"]        = model.rstrip()
    if mfr:   fields["manufacturer"] = mfr.rstrip()

    return fields

@api_router.post("/ocr/scan", response_model=OCRResult)
async def ocr_scan(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    contents = await file.read()
    if len(contents) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image too large (max 15 MB)")
    
    try:
        img = Image.open(BytesIO(contents)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Could not decode image")
    
    # FAST PATH: Try barcode first
    barcodes = []
    if PYZBAR_AVAILABLE:
        try:
            decoded = decode_barcode(img)
            barcodes = [{"type": bc.type, "data": bc.data.decode("utf-8", errors="replace")} for bc in decoded]
        except Exception as e:
            logger.warning(f"pyzbar failed: {e}")
    
    # If we got barcodes, return immediately (fast)
    if barcodes:
        extracted = _extract_fields_from_text(barcodes[0]["data"])
        return OCRResult(
            raw_text=barcodes[0]["data"],
            barcodes=barcodes,
            extracted_fields=extracted,
            engine_used="pyzbar",
            confidence=0.95,
        )
    
    # SLOW PATH: Only run Tesseract if no barcode found
    raw_text = ""
    if TESSERACT_AVAILABLE:
        try:
            w, h = img.size
            if w < 800:
                scale = 800 / w
                img_scaled = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            else:
                img_scaled = img
            
            raw_text = pytesseract.image_to_string(img_scaled, config="--oem 3 --psm 6")
        except Exception as e:
            logger.warning(f"tesseract failed: {e}")
    
    extracted = _extract_fields_from_text(raw_text)
    
    return OCRResult(
        raw_text=raw_text,
        barcodes=barcodes,
        extracted_fields=extracted,
        engine_used="tesseract" if raw_text else "none",
        confidence=0.6 if raw_text else 0.0,
    )

# ══════════════════════════════════════════════════════════════════════════════
# AUTH
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/auth/register", response_model=TokenResponse)
async def register(user: UserCreate):
    existing = await db.users.find_one({"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id  = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "name": user.name,
        "email": user.email,
        "password_hash": hash_password(user.password),
        "organization": user.organization,
        "is_pro": False,
        "wo_count": 0,
        "time_saved_minutes": 0.0,
        "created_at": now_iso_utc(),
    }
    await db.users.insert_one(user_doc)
    token = create_token(user_id=user_doc["id"], email=user_doc["email"])
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user_doc["id"], name=user_doc["name"], email=user_doc["email"],
            organization=user_doc.get("organization"), is_pro=False,
            wo_count=0, time_saved_minutes=0.0, created_at=user_doc["created_at"],
        ),
    )

@api_router.post("/auth/login", response_model=TokenResponse)
async def login(credentials_in: UserLogin):
    user = await db.users.find_one({"email": credentials_in.email})
    if not user or not verify_password(credentials_in.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_token(user_id=user["id"], email=user["email"])
    return TokenResponse(
        access_token=token,
        user=UserResponse(
            id=user["id"], name=user["name"], email=user["email"],
            organization=user.get("organization"), is_pro=user.get("is_pro", False),
            wo_count=user.get("wo_count", 0), time_saved_minutes=user.get("time_saved_minutes", 0.0),
            created_at=user["created_at"],
        ),
    )

@api_router.get("/auth/me", response_model=UserResponse)
async def get_me(user: dict = Depends(get_current_user)):
    return UserResponse(
        id=user["id"], name=user["name"], email=user["email"],
        organization=user.get("organization"), is_pro=user.get("is_pro", False),
        wo_count=user.get("wo_count", 0), time_saved_minutes=user.get("time_saved_minutes", 0.0),
        created_at=user["created_at"],
    )


# FIX #2: Seed / dummy user endpoint ─────────────────────────────────────────
# Only available outside production. Hit POST /api/auth/seed-demo to
# create (or confirm existence of) a ready-to-use demo account.
# Credentials are always: email=demo@huddle.local  password=demo1234
@api_router.post("/auth/seed-demo")
async def seed_demo_user():
    """
    Create a demo user for local development and testing.
    Disabled in production (ENV=production).
    """
    if IS_PRODUCTION:
        raise HTTPException(status_code=404, detail="Not found")

    demo_email    = "demo@huddle.local"
    demo_password = "demo1234"

    existing = await db.users.find_one({"email": demo_email})
    if existing:
        return {
            "message": "Demo user already exists — ready to log in",
            "email": demo_email,
            "password": demo_password,
        }

    user_doc = {
        "id": str(uuid.uuid4()),
        "name": "Demo User",
        "email": demo_email,
        "password_hash": hash_password(demo_password),
        "organization": "Demo Organisation",
        "is_pro": True,
        "wo_count": 0,
        "time_saved_minutes": 0.0,
        "created_at": now_iso_utc(),
    }
    await db.users.insert_one(user_doc)
    return {
        "message": "Demo user created",
        "email": demo_email,
        "password": demo_password,
    }


# ══════════════════════════════════════════════════════════════════════════════
# WORK ORDERS
# ══════════════════════════════════════════════════════════════════════════════

def _build_fsm_payload(wo: dict, user: dict) -> dict:
    """Build a ServiceMax-compatible FSM payload from a work order."""
    return {
        "WorkOrder": {
            "Name": wo.get("wo_id"),
            "SerialNumber": wo.get("serial_number"),
            "AssetId": wo.get("asset_id"),
            "Subject": wo.get("problem_description", ""),
            "Description": wo.get("work_performed", ""),
            "Status": wo.get("status", "draft").capitalize(),
            "Priority": wo.get("risk_level", "Low"),
            "StartDate": wo.get("created_at"),
            "EndDate": wo.get("updated_at"),
            "TechnicianName": user.get("name", ""),
            "TechnicianEmail": user.get("email", ""),
            "PartsUsed": [{"PartNumber": p} for p in wo.get("parts_used", [])],
            "ComplianceChecklist": wo.get("compliance", {}),
            "CustomerSignedOff": wo.get("customer_signed", False),
            "CustomerName": wo.get("customer_name", ""),
        }
    }

@api_router.post("/workorders", response_model=WorkOrderResponse)
async def create_work_order(wo: WorkOrderCreate, user: dict = Depends(get_current_user)):
    wo_id = str(uuid.uuid4())
    now   = now_iso_utc()
    wo_doc = {
        "id": wo_id,
        "user_id": user["id"],
        **wo.model_dump(),
        "compliance": wo.compliance.model_dump(),
        "parts_used": wo.parts_used or [],
        "photo_ids": wo.photo_ids or [],
        "created_at": now,
        "updated_at": now,
        "customer_signed": False,
        "customer_name": None,
        "customer_email": None,
        "fsm_payload": None,
    }
    wo_doc["fsm_payload"] = _build_fsm_payload(wo_doc, user)
    await db.work_orders.insert_one(wo_doc)
    await db.users.update_one({"id": user["id"]}, {"$inc": {"wo_count": 1}})
    return WorkOrderResponse(**wo_doc)

@api_router.get("/workorders", response_model=List[WorkOrderResponse])
async def list_work_orders(limit: int = 50, user: dict = Depends(get_current_user)):
    wos = await db.work_orders.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(limit)
    return [WorkOrderResponse(**wo) for wo in wos]

@api_router.get("/workorders/{wo_id}", response_model=WorkOrderResponse)
async def get_work_order(wo_id: str, user: dict = Depends(get_current_user)):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]}, {"_id": 0})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return WorkOrderResponse(**wo)

@api_router.put("/workorders/{wo_id}", response_model=WorkOrderResponse)
async def update_work_order(wo_id: str, wo_update: WorkOrderCreate, user: dict = Depends(get_current_user)):
    existing = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]})
    if not existing:
        raise HTTPException(status_code=404, detail="Work order not found")
    update_data = wo_update.model_dump()
    update_data["compliance"] = wo_update.compliance.model_dump()
    update_data["updated_at"] = now_iso_utc()
    await db.work_orders.update_one({"id": wo_id}, {"$set": update_data})
    updated = await db.work_orders.find_one({"id": wo_id}, {"_id": 0})
    return WorkOrderResponse(**updated)

@api_router.post("/workorders/{wo_id}/complete", response_model=WorkOrderResponse)
async def complete_work_order(wo_id: str, user: dict = Depends(get_current_user)):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    await db.work_orders.update_one(
        {"id": wo_id}, {"$set": {"status": "completed", "updated_at": now_iso_utc()}}
    )
    updated = await db.work_orders.find_one({"id": wo_id}, {"_id": 0})
    return WorkOrderResponse(**updated)


# ══════════════════════════════════════════════════════════════════════════════
# PHOTO ATTACHMENTS
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/workorders/{wo_id}/photos")
async def upload_photo(
    wo_id: str,
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Photo too large (max 10 MB)")

    try:
        img = Image.open(BytesIO(contents))
        img.thumbnail((1600, 1600), Image.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=85)
        img_data = base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        img_data = base64.b64encode(contents).decode("utf-8")

    photo_doc = {
        "id": str(uuid.uuid4()),
        "work_order_id": wo_id,
        "user_id": user["id"],
        "filename": file.filename or "photo.jpg",
        "data": img_data,
        "uploaded_at": now_iso_utc(),
    }
    await db.photos.insert_one(photo_doc)
    await db.work_orders.update_one(
        {"id": wo_id},
        {"$push": {"photo_ids": photo_doc["id"]}, "$set": {"updated_at": now_iso_utc()}},
    )
    return {"photo_id": photo_doc["id"], "filename": photo_doc["filename"]}

@api_router.get("/photos/{photo_id}")
async def get_photo(photo_id: str, user: dict = Depends(get_current_user)):
    photo = await db.photos.find_one({"id": photo_id, "user_id": user["id"]}, {"_id": 0})
    if not photo:
        raise HTTPException(status_code=404, detail="Photo not found")
    return {"photo_id": photo_id, "data": photo["data"], "filename": photo["filename"]}


# ══════════════════════════════════════════════════════════════════════════════
# VOICE NOTES
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/voice/transcribe", response_model=VoiceTranscribeResult)
async def transcribe_voice(
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
):
    contents = await file.read()
    if len(contents) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio too large (max 25 MB)")

    transcript = ""
    confidence = 0.0

    try:
        import speech_recognition as sr
        recognizer = sr.Recognizer()
        audio_file = BytesIO(contents)
        with sr.AudioFile(audio_file) as source:
            audio = recognizer.record(source)
        transcript = recognizer.recognize_google(audio)
        confidence = 0.85
    except ImportError:
        transcript = ""
        confidence = 0.0
    except Exception as e:
        logger.warning(f"Voice transcription failed: {e}")

    note_id = str(uuid.uuid4())
    note_doc = {
        "id": note_id,
        "user_id": user["id"],
        "data": base64.b64encode(contents).decode("utf-8"),
        "transcript": transcript,
        "created_at": now_iso_utc(),
    }
    await db.voice_notes.insert_one(note_doc)

    extracted = _extract_fields_from_text(transcript) if transcript else {}

    return VoiceTranscribeResult(
        transcript=transcript,
        extracted_fields=extracted,
        confidence=confidence,
    )


# ══════════════════════════════════════════════════════════════════════════════
# SMART FILL
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/smartfill/suggest", response_model=List[SmartFillSuggestion])
async def get_smart_fill_suggestions(
    current_wo: WorkOrderCreate,
    user: dict = Depends(get_current_user),
):
    suggestions: List[SmartFillSuggestion] = []

    serial_prefix = current_wo.serial_number[:6] if len(current_wo.serial_number) >= 6 else current_wo.serial_number
    past = await db.work_orders.find(
        {
            "user_id": user["id"],
            "serial_number": {"$regex": f"^{re.escape(serial_prefix)}", "$options": "i"},
            "status": "completed",
        },
        {"_id": 0},
    ).sort("created_at", -1).to_list(20)

    if not past:
        return suggestions

    from collections import Counter
    all_parts: List[str] = []
    for wo in past:
        all_parts.extend(wo.get("parts_used", []))
    part_counts = Counter(all_parts)
    top_parts = [p for p, _ in part_counts.most_common(5)]
    if top_parts and not current_wo.parts_used:
        suggestions.append(SmartFillSuggestion(
            field="parts_used",
            value=" ".join(top_parts),
            confidence=round(part_counts.most_common(1)[0][1] / len(past), 2),
            source="history",
        ))

    risk_counts = Counter(wo.get("risk_level", "Low") for wo in past)
    top_risk, top_risk_count = risk_counts.most_common(1)[0]
    if top_risk != current_wo.risk_level and top_risk_count >= 2:
        suggestions.append(SmartFillSuggestion(
            field="risk_level",
            value=top_risk,
            confidence=round(top_risk_count / len(past), 2),
            source="history",
        ))

    if not current_wo.model:
        models = Counter(wo.get("model") for wo in past if wo.get("model"))
        if models:
            top_model, _ = models.most_common(1)[0]
            suggestions.append(SmartFillSuggestion(field="model", value=top_model, confidence=0.9, source="history"))

    if not current_wo.manufacturer:
        mfrs = Counter(wo.get("manufacturer") for wo in past if wo.get("manufacturer"))
        if mfrs:
            top_mfr, _ = mfrs.most_common(1)[0]
            suggestions.append(SmartFillSuggestion(field="manufacturer", value=top_mfr, confidence=0.9, source="history"))

    if not current_wo.work_performed:
        texts = [wo.get("work_performed", "") for wo in past if wo.get("work_performed")]
        if texts:
            suggestions.append(SmartFillSuggestion(
                field="work_performed", value=texts[0], confidence=0.6, source="history",
            ))

    return suggestions


# ══════════════════════════════════════════════════════════════════════════════
# ASSET HISTORY
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/assets/{serial_number}/history")
async def get_asset_history(serial_number: str, limit: int = 20, user: dict = Depends(get_current_user)):
    history = await db.work_orders.find(
        {"serial_number": {"$regex": f"^{re.escape(serial_number)}$", "$options": "i"}},
        {"_id": 0, "id": 1, "wo_id": 1, "problem_description": 1, "work_performed": 1,
         "parts_used": 1, "risk_level": 1, "status": 1, "created_at": 1,
         "technician_notes": 1, "compliance": 1},
    ).sort("created_at", -1).to_list(limit)

    total_services = len(history)
    open_issues = [h for h in history if h.get("risk_level") == "High" and h.get("status") != "completed"]

    return {
        "serial_number": serial_number,
        "total_services": total_services,
        "open_issues": len(open_issues),
        "history": history,
    }

@api_router.get("/assets/{serial_number}/parts-frequency")
async def get_parts_frequency(serial_number: str, user: dict = Depends(get_current_user)):
    from collections import Counter
    wos = await db.work_orders.find(
        {"serial_number": {"$regex": f"^{re.escape(serial_number[:6])}", "$options": "i"}},
        {"_id": 0, "parts_used": 1},
    ).to_list(200)

    all_parts: List[str] = []
    for wo in wos:
        all_parts.extend(wo.get("parts_used", []))

    return {"parts": [{"part": p, "count": c} for p, c in Counter(all_parts).most_common(20)]}


# ══════════════════════════════════════════════════════════════════════════════
# EXPORT
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/export/json")
async def export_json(request: ExportRequest, user: dict = Depends(get_current_user)):
    work_orders = await db.work_orders.find(
        {"id": {"$in": request.work_order_ids}, "user_id": user["id"]}, {"_id": 0}
    ).to_list(100)
    if request.target_system == "servicemax":
        return {"format": "servicemax_fsm", "work_orders": [wo.get("fsm_payload", {}) for wo in work_orders]}
    return {"format": "huddle_native", "work_orders": work_orders}

@api_router.post("/export/csv")
async def export_csv(request: ExportRequest, user: dict = Depends(get_current_user)):
    work_orders = await db.work_orders.find(
        {"id": {"$in": request.work_order_ids}, "user_id": user["id"]}, {"_id": 0}
    ).to_list(100)
    headers = ["wo_id", "serial_number", "asset_id", "model", "manufacturer",
               "location", "risk_level", "status", "created_at", "duration_seconds"]
    rows = []
    for wo in work_orders:
        rows.append(",".join(str(wo.get(h, "")) for h in headers))
    return {
        "format": "csv",
        "content": ",".join(headers) + "\n" + "\n".join(rows),
        "filename": f"huddle_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
    }


# ══════════════════════════════════════════════════════════════════════════════
# SIGNATURE
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/workorders/{wo_id}/signature")
async def add_signature(wo_id: str, request: SignatureRequest, user: dict = Depends(get_current_user)):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    sig_doc = {
        "id": str(uuid.uuid4()),
        "work_order_id": wo_id,
        "user_id": user["id"],
        "signature_data": request.signature_data,
        "customer_name": request.customer_name,
        "customer_email": request.customer_email,
        "signed_at": now_iso_utc(),
        "signature_hash": __import__("hashlib").sha256(
            request.signature_data.encode()
        ).hexdigest(),
    }
    await db.signatures.insert_one(sig_doc)
    await db.work_orders.update_one(
        {"id": wo_id},
        {"$set": {
            "customer_signed": True,
            "customer_name": request.customer_name,
            "customer_email": request.customer_email,
            "signature_id": sig_doc["id"],
            "updated_at": now_iso_utc(),
        }},
    )
    return {"success": True, "signature_id": sig_doc["id"]}


# ══════════════════════════════════════════════════════════════════════════════
# EMAIL
# ══════════════════════════════════════════════════════════════════════════════

def _send_email_smtp(
    recipient: str,
    subject: str,
    html_body: str,
    pdf_bytes: Optional[bytes] = None,
    pdf_filename: str = "huddle_debrief.pdf",
) -> bool:
    if not SMTP_HOST or not SMTP_USER:
        logger.warning("SMTP not configured — skipping actual send")
        return False

    msg = MIMEMultipart("mixed")
    msg["Subject"] = subject
    msg["From"]    = SMTP_FROM
    msg["To"]      = recipient

    msg.attach(MIMEText(html_body, "html"))

    if pdf_bytes:
        att = MIMEApplication(pdf_bytes, _subtype="pdf")
        att.add_header("Content-Disposition", "attachment", filename=pdf_filename)
        msg.attach(att)

    context = ssl.create_default_context()
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_FROM, [recipient], msg.as_string())
        return True
    except Exception as e:
        logger.error(f"SMTP send failed: {e}")
        return False


def _build_email_html(wo: dict, technician_name: str, message: Optional[str]) -> str:
    compliance = wo.get("compliance", {})
    all_ok = all(compliance.values()) if compliance else False
    risk = wo.get("risk_level", "Low")
    risk_color = {"Low": "#22C55E", "Medium": "#F59E0B", "High": "#EF4444"}.get(risk, "#94A3B8")

    parts_html = "".join(f"<li>{p}</li>" for p in wo.get("parts_used", [])) or "<li>None recorded</li>"

    compliance_rows = ""
    labels = {
        "electrical_safety": "Electrical Safety (5.3)",
        "performance_verification": "Performance Verification (5.4)",
        "calibration": "Calibration (5.5)",
        "visual_inspection": "Visual Inspection (5.6)",
        "parts_traceability": "Parts Traceability (6.2)",
        "risk_assessment": "Risk Assessment (4.3)",
        "documentation": "Documentation (7.1)",
    }
    for key, label in labels.items():
        ok = compliance.get(key, False)
        icon  = "✅" if ok else "⬜"
        compliance_rows += f"<tr><td>{icon}</td><td>{label}</td></tr>"

    custom_msg = f"<p><em>{message}</em></p><hr>" if message else ""

    return f"""
<!DOCTYPE html><html><body style="font-family:sans-serif;max-width:600px;margin:auto;color:#1a202c">
<div style="background:#0A0D14;padding:20px;border-radius:8px 8px 0 0">
  <h1 style="color:white;margin:0">🔧 Huddle Service Debrief</h1>
  <p style="color:#94A3B8;margin:4px 0 0">Work Order: <strong style="color:white">{wo.get('wo_id','N/A')}</strong></p>
</div>
<div style="border:1px solid #e2e8f0;border-top:none;padding:24px;border-radius:0 0 8px 8px">
  {custom_msg}
  <table style="width:100%;border-collapse:collapse;margin-bottom:16px">
    <tr><td style="padding:8px;color:#718096">Serial Number</td><td style="padding:8px;font-weight:600">{wo.get('serial_number','N/A')}</td></tr>
    <tr style="background:#f7fafc"><td style="padding:8px;color:#718096">Model</td><td style="padding:8px">{wo.get('model','N/A')}</td></tr>
    <tr><td style="padding:8px;color:#718096">Location</td><td style="padding:8px">{wo.get('location','N/A')}</td></tr>
    <tr style="background:#f7fafc"><td style="padding:8px;color:#718096">Risk Level</td>
      <td style="padding:8px"><span style="background:{risk_color};color:white;padding:2px 8px;border-radius:4px;font-size:12px">{risk}</span></td></tr>
    <tr><td style="padding:8px;color:#718096">AS/NZS 3551</td>
      <td style="padding:8px"><strong style="color:{'#22C55E' if all_ok else '#F59E0B'}">{'✅ Compliant' if all_ok else '⚠️ Review Required'}</strong></td></tr>
  </table>
  <h3>Work Performed</h3><p>{wo.get('work_performed','Not specified')}</p>
  <h3>Parts Used</h3><ul>{parts_html}</ul>
  <h3>Compliance Checklist</h3>
  <table style="width:100%;border-collapse:collapse">{compliance_rows}</table>
  <hr style="margin:20px 0">
  <p style="color:#718096;font-size:12px">Serviced by <strong>{technician_name}</strong> via Huddle FSE Debrief Tool.</p>
</div></body></html>
"""


async def _send_wo_email_task(
    wo: dict,
    user: dict,
    recipient_email: str,
    include_pdf: bool,
    message: Optional[str],
    email_id: str,
):
    pdf_bytes = None
    if include_pdf and PDF_BUILDER_AVAILABLE:
        try:
            signature = await db.signatures.find_one({"work_order_id": wo["id"]}, {"_id": 0})
            app_url = os.environ.get("APP_URL", "https://huddle.app")
            pdf_bytes = build_debrief_pdf(
                work_order={**wo, "technician_name": user.get("name", "FSE")},
                signature_data=signature.get("signature_data") if signature else None,
                qr_url=f"{app_url}/verify/{wo['id']}",
            )
        except Exception as e:
            logger.error(f"PDF generation for email failed: {e}")

    html = _build_email_html(wo, user.get("name", "FSE"), message)
    subject = f"Service Debrief — WO {wo.get('wo_id', '')} | {wo.get('serial_number', '')}"
    pdf_fn  = f"huddle_debrief_{wo.get('wo_id', 'WO')}_{datetime.now().strftime('%Y%m%d')}.pdf"

    sent = _send_email_smtp(recipient_email, subject, html, pdf_bytes, pdf_fn)

    await db.email_logs.update_one(
        {"id": email_id},
        {"$set": {"status": "sent" if sent else "smtp_not_configured", "sent_at": now_iso_utc()}},
    )


@api_router.post("/workorders/{wo_id}/send-email")
async def send_work_order_email(
    wo_id: str,
    request: EmailRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]}, {"_id": 0})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    email_record = {
        "id": str(uuid.uuid4()),
        "work_order_id": wo_id,
        "recipient_email": request.recipient_email,
        "sender_id": user["id"],
        "sender_name": user.get("name", "FSE"),
        "message": request.message,
        "include_pdf": request.include_pdf,
        "status": "sending",
        "created_at": now_iso_utc(),
    }
    await db.email_logs.insert_one(email_record)

    background_tasks.add_task(
        _send_wo_email_task,
        wo, user, request.recipient_email,
        request.include_pdf, request.message, email_record["id"],
    )

    return {
        "success": True,
        "email_id": email_record["id"],
        "message": f"Email queued for {request.recipient_email}",
        "smtp_configured": bool(SMTP_HOST and SMTP_USER),
    }


# ══════════════════════════════════════════════════════════════════════════════
# PDF
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/workorders/{wo_id}/pdf")
async def get_work_order_pdf(wo_id: str, user: dict = Depends(get_current_user)):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]}, {"_id": 0})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    if not PDF_BUILDER_AVAILABLE:
        raise HTTPException(status_code=503, detail="PDF generation unavailable (reportlab not installed)")

    signature = await db.signatures.find_one({"work_order_id": wo_id, "user_id": user["id"]}, {"_id": 0})
    try:
        app_url = os.environ.get("APP_URL", "https://huddle.app")
        pdf_bytes = build_debrief_pdf(
            work_order={**wo, "technician_name": user.get("name", "FSE")},
            signature_data=signature.get("signature_data") if signature else None,
            qr_url=f"{app_url}/verify/{wo_id}",
        )
        return {
            "format": "pdf",
            "content": base64.b64encode(pdf_bytes).decode("utf-8"),
            "filename": f"huddle_debrief_{wo['wo_id']}_{datetime.now().strftime('%Y%m%d')}.pdf",
        }
    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")


# ══════════════════════════════════════════════════════════════════════════════
# QR CODE
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/workorders/{wo_id}/qr")
async def get_work_order_qr(wo_id: str, user: dict = Depends(get_current_user)):
    wo = await db.work_orders.find_one({"id": wo_id, "user_id": user["id"]})
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    if not QR_AVAILABLE:
        raise HTTPException(status_code=503, detail="QR not available")

    app_url = os.environ.get("APP_URL", "https://huddle.app")
    qr_url  = f"{app_url}/verify/{wo_id}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return {"qr_code": base64.b64encode(buf.getvalue()).decode("utf-8"), "url": qr_url}


# ══════════════════════════════════════════════════════════════════════════════
# TIMER
# ══════════════════════════════════════════════════════════════════════════════

MANUAL_DEBRIEF_SECONDS = 870  # 14.5 min industry benchmark

@api_router.post("/timer/start")
async def start_timer(body: TimerStartRequest, user: dict = Depends(get_current_user)):
    session = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "start_time": now_iso_utc(),
        "end_time": None,
        "duration_seconds": None,
        "work_order_id": body.work_order_id,
    }
    await db.timer_sessions.insert_one(session)
    return {"session_id": session["id"], "start_time": session["start_time"]}

@api_router.post("/timer/{session_id}/stop")
async def stop_timer(session_id: str, work_order_id: Optional[str] = None, user: dict = Depends(get_current_user)):
    session = await db.timer_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not session:
        raise HTTPException(status_code=404, detail="Timer session not found")

    start_time    = parse_iso_utc(session["start_time"])
    end_time      = datetime.now(timezone.utc)
    duration_secs = int((end_time - start_time).total_seconds())
    time_saved    = max(0, MANUAL_DEBRIEF_SECONDS - duration_secs)
    time_saved_min = time_saved / 60

    await db.timer_sessions.update_one(
        {"id": session_id},
        {"$set": {
            "end_time": end_time.isoformat().replace("+00:00", "Z"),
            "duration_seconds": duration_secs,
            "time_saved_seconds": time_saved,
            "work_order_id": work_order_id or session.get("work_order_id"),
        }},
    )
    await db.users.update_one({"id": user["id"]}, {"$inc": {"time_saved_minutes": time_saved_min}})

    if work_order_id or session.get("work_order_id"):
        target_wo = work_order_id or session.get("work_order_id")
        await db.work_orders.update_one(
            {"id": target_wo},
            {"$set": {"duration_seconds": duration_secs}},
        )

    return {
        "session_id": session_id,
        "duration_seconds": duration_secs,
        "duration_formatted": f"{duration_secs // 60}m {duration_secs % 60}s",
        "time_saved_seconds": time_saved,
        "time_saved_formatted": f"{time_saved // 60}m {time_saved % 60}s",
        "benchmark_seconds": MANUAL_DEBRIEF_SECONDS,
        "personal_best": duration_secs,
    }


# ══════════════════════════════════════════════════════════════════════════════
# EQUIPMENT DATABASE
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/equipment/{serial_prefix}")
async def get_equipment_suggestions(serial_prefix: str, user: dict = Depends(get_current_user)):
    equipment = await db.equipment_db.find(
        {"serial_prefix": {"$regex": f"^{re.escape(serial_prefix[:4])}", "$options": "i"}}, {"_id": 0}
    ).to_list(10)
    user_equipment = await db.work_orders.find(
        {"user_id": user["id"], "serial_number": {"$regex": f"^{re.escape(serial_prefix[:4])}", "$options": "i"}},
        {"_id": 0, "serial_number": 1, "model": 1, "manufacturer": 1},
    ).to_list(10)
    return {"known_equipment": equipment, "your_history": user_equipment}

@api_router.post("/equipment/fingerprint")
async def add_equipment_fingerprint(
    serial_number: str, model: str, manufacturer: str,
    common_parts: Optional[List[str]] = None,
    common_issues: Optional[List[str]] = None,
    user: dict = Depends(get_current_user),
):
    fingerprint = {
        "id": str(uuid.uuid4()),
        "serial_prefix": serial_number[:6] if len(serial_number) >= 6 else serial_number,
        "model": model,
        "manufacturer": manufacturer,
        "common_parts": common_parts or [],
        "common_issues": common_issues or [],
        "contributed_by": user["id"],
        "created_at": now_iso_utc(),
        "usage_count": 1,
    }
    await db.equipment_db.insert_one(fingerprint)
    return {"success": True, "fingerprint_id": fingerprint["id"]}


# ══════════════════════════════════════════════════════════════════════════════
# STATS
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/stats/dashboard")
async def get_dashboard_stats(user: dict = Depends(get_current_user)):
    total      = await db.work_orders.count_documents({"user_id": user["id"]})
    completed  = await db.work_orders.count_documents({"user_id": user["id"], "status": "completed"})
    draft      = await db.work_orders.count_documents({"user_id": user["id"], "status": "draft"})

    recent = await db.work_orders.find(
        {"user_id": user["id"]},
        {"_id": 0, "id": 1, "wo_id": 1, "serial_number": 1, "status": 1,
         "created_at": 1, "risk_level": 1, "duration_seconds": 1},
    ).sort("created_at", -1).to_list(5)

    compliant = await db.work_orders.count_documents({
        "user_id": user["id"], "status": "completed",
        "compliance.electrical_safety": True,
        "compliance.performance_verification": True,
        "compliance.calibration": True,
        "compliance.visual_inspection": True,
    })
    compliance_rate = round(compliant / completed * 100, 1) if completed > 0 else 100.0

    timer_data = await db.timer_sessions.find(
        {"user_id": user["id"], "duration_seconds": {"$ne": None}},
        {"_id": 0, "duration_seconds": 1},
    ).to_list(200)
    avg_duration = 0
    if timer_data:
        avg_duration = round(sum(t["duration_seconds"] for t in timer_data) / len(timer_data))

    return {
        "total_work_orders": total,
        "completed_work_orders": completed,
        "draft_work_orders": draft,
        "time_saved_minutes": round(user.get("time_saved_minutes", 0), 1),
        "time_saved_hours": round(user.get("time_saved_minutes", 0) / 60, 1),
        "compliance_rate": compliance_rate,
        "avg_completion_seconds": avg_duration,
        "avg_completion_formatted": f"{avg_duration // 60}m {avg_duration % 60}s" if avg_duration else "N/A",
        "recent_work_orders": recent,
        "is_pro": user.get("is_pro", False),
    }


# ══════════════════════════════════════════════════════════════════════════════
# PUBLIC VERIFICATION
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/verify/{wo_id}")
async def verify_work_order(wo_id: str):
    wo = await db.work_orders.find_one(
        {"id": wo_id},
        {"_id": 0, "wo_id": 1, "serial_number": 1, "status": 1, "created_at": 1,
         "customer_signed": 1, "customer_name": 1, "model": 1, "manufacturer": 1,
         "compliance": 1, "risk_level": 1},
    )
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    return {"verified": True, "work_order": wo, "verification_time": now_iso_utc()}


# ══════════════════════════════════════════════════════════════════════════════
# HEALTH  (also registered directly on `app` below — see FIX #1)
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "huddle-api",
        "version": "2.3",
        "capabilities": {
            "ocr_barcode": PYZBAR_AVAILABLE,
            "ocr_text": TESSERACT_AVAILABLE,
            "pdf_generation": PDF_BUILDER_AVAILABLE,
            "qr_codes": QR_AVAILABLE,
            "email_smtp": bool(SMTP_HOST and SMTP_USER),
        },
    }


# ══════════════════════════════════════════════════════════════════════════════
# STANDARDS & INDUSTRY
# ══════════════════════════════════════════════════════════════════════════════

@api_router.get("/standards/industries")
async def get_industries():
    return INDUSTRY_CATEGORIES

@api_router.get("/standards/device-types/{industry}")
async def get_device_types(industry: str):
    cat = INDUSTRY_CATEGORIES.get(industry)
    if not cat:
        raise HTTPException(status_code=404, detail="Industry not found")
    if industry == "biomedical":
        return ASNZS3551_TESTS
    elif industry == "test_and_tag":
        return ASNZS3760_DEVICE_TYPES
    else:
        return {"demo": {"label": cat["label"], "note": cat.get("demo_note", ""), "demo_readings": cat.get("demo_readings", {})}}

@api_router.get("/standards/tests/{device_type}")
async def get_test_schema(device_type: str):
    schema = ASNZS3760_DEVICE_TYPES.get(device_type) or ASNZS3551_TESTS.get(device_type)
    if not schema:
        raise HTTPException(status_code=404, detail="Device type not found")
    return schema


# ══════════════════════════════════════════════════════════════════════════════
# ESA615 FILE PARSER
# ══════════════════════════════════════════════════════════════════════════════

@api_router.post("/esa615/parse")
async def parse_esa615(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """Parse a Fluke ESA615 .txt output file and return structured test records."""
    contents = (await file.read()).decode("utf-8", errors="replace")
    records = []
    current_header = {}
    current_body = {}
    in_header = False
    in_body = False
    current_test = None

    for line in contents.splitlines():
        line = line.strip()
        # Strip line number prefix if present (tab-separated)
        if "\t" in line:
            line = line.split("\t", 1)[-1].strip()

        line_upper = line.upper()
        if line_upper in ("<HEADER>", "<HEADER"):
            in_header = True
            current_header = {}
        elif "<" in line and "HEADER" in line and "\\" in line:
            in_header = False
        elif line_upper in ("<BODY>", "<BODY"):
            in_body = True
            current_body = {}
        elif "<" in line and "BODY" in line and "\\" in line:
            in_body = False
            records.append({"header": current_header, "readings": current_body})
            current_header = {}
            current_body = {}
        elif in_header and "=" in line:
            k, v = line.split("=", 1)
            current_header[k.strip()] = v.strip()
        elif in_body:
            if line.startswith("<TEST="):
                current_test = line[6:].rstrip(">")
            elif "<" in line and "TEST" in line and "\\" in line:
                current_test = None
            elif current_test and "," in line:
                parts = line.split(",")
                if len(parts) >= 4:
                    value_raw = parts[2].strip()
                    result = parts[3].strip()
                    # Extract numeric value (strip leading type char like O, U, M, V)
                    numeric = value_raw[1:] if value_raw and value_raw[0].isalpha() else value_raw
                    field_key = ESA615_FIELD_MAP.get(current_test)
                    if field_key and numeric not in ("-", ""):
                        current_body[field_key] = {
                            "value": numeric,
                            "raw": value_raw,
                            "result": result,
                            "test": current_test,
                        }

    # Format into work-order-ready payloads
    output = []
    for rec in records:
        h = rec["header"]
        readings = {k: v["value"] for k, v in rec["readings"].items()}
        results = {k: v["result"] for k, v in rec["readings"].items()}
        overall = "PASS" if all(v == "P" for v in results.values()) else "FAIL"
        output.append({
            "equipment_id": h.get("NAME", ""),
            "serial_number": h.get("DUTSN", ""),
            "date": h.get("DATEOFTEST", ""),
            "time": h.get("TIMEOFTEST", ""),
            "duration_seconds": int(h.get("TESTDURATION", 0)),
            "standard": h.get("MASTERFILE", "AS-NZS_3551_CL1").replace("_", "/").replace("-", " "),
            "tester_sn": h.get("ESA615SN", ""),
            "test_readings": readings,
            "test_results": results,
            "overall_result": overall,
            "device_type": "class1_biomedical",
            "industry": "biomedical",
        })

    return {"records": output, "count": len(output)}


# ══════════════════════════════════════════════════════════════════════════════
# OFFLINE SYNC
# ══════════════════════════════════════════════════════════════════════════════

class OfflineSyncRequest(BaseModel):
    work_orders: List[WorkOrderCreate]

@api_router.post("/sync/offline")
async def sync_offline_work_orders(
    request: OfflineSyncRequest,
    user: dict = Depends(get_current_user),
):
    """Accept a batch of work orders created offline and upsert them."""
    synced = []
    failed = []

    for wo in request.work_orders:
        try:
            # Check if already synced via offline_id
            if wo.offline_id:
                existing = await db.work_orders.find_one({"offline_id": wo.offline_id})
                if existing:
                    synced.append({"offline_id": wo.offline_id, "id": existing["id"], "status": "already_synced"})
                    continue

            wo_id = str(uuid.uuid4())
            now = now_iso_utc()
            wo_doc = {
                "id": wo_id,
                "user_id": user["id"],
                **wo.model_dump(),
                "compliance": wo.compliance.model_dump(),
                "parts_used": wo.parts_used or [],
                "photo_ids": wo.photo_ids or [],
                "created_at": now,
                "updated_at": now,
                "synced_at": now,
                "customer_signed": False,
                "customer_name": None,
                "customer_email": None,
                "fsm_payload": None,
            }
            wo_doc["fsm_payload"] = _build_fsm_payload(wo_doc, user)
            await db.work_orders.insert_one(wo_doc)
            await db.users.update_one({"id": user["id"]}, {"$inc": {"wo_count": 1}})
            synced.append({"offline_id": wo.offline_id, "id": wo_id, "status": "synced"})
        except Exception as e:
            failed.append({"offline_id": wo.offline_id, "error": str(e)})

    return {"synced": synced, "failed": failed, "total": len(request.work_orders)}


# ══════════════════════════════════════════════════════════════════════════════
# APP WIRING
# ══════════════════════════════════════════════════════════════════════════════

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── FIX #1: Register /api/health directly on `app` so it can never be
# shadowed by the SPA catch-all route below, regardless of route resolution
# order. Railway hits exactly this path for its health check.
@app.get("/api/health", include_in_schema=False)
async def health_check_direct():
    return {
        "status": "healthy",
        "service": "huddle-api",
        "version": "2.3",
        "capabilities": {
            "ocr_barcode": PYZBAR_AVAILABLE,
            "ocr_text": TESSERACT_AVAILABLE,
            "pdf_generation": PDF_BUILDER_AVAILABLE,
            "qr_codes": QR_AVAILABLE,
            "email_smtp": bool(SMTP_HOST and SMTP_USER),
        },
    }

# ── Serve React build when frontend/dist or frontend/build exists ─────────────
_FRONTEND_CANDIDATES = [
    Path("/app/frontend/dist"),     # Vite production build (Docker)
    Path("/app/frontend/build"),    # CRA production build (Docker)
    ROOT_DIR.parent / "frontend" / "dist",   # Vite local build
    ROOT_DIR.parent / "frontend" / "build",  # CRA local build
]
_FRONTEND_BUILD = next((p for p in _FRONTEND_CANDIDATES if p.exists()), None)

if _FRONTEND_BUILD:
    _static_dir = _FRONTEND_BUILD / "assets" if (_FRONTEND_BUILD / "assets").exists() else _FRONTEND_BUILD / "static"
    if _static_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(_static_dir)), name="static")

    @app.get("/{full_path:path}")
    async def serve_react(full_path: str):
        # API routes are handled by api_router — do not intercept them.
        # Note: raising 404 here for api/* paths is intentional; if an /api/*
        # route doesn't exist on api_router it genuinely should 404.
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        index = _FRONTEND_BUILD / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(status_code=404, detail="Frontend not built")
