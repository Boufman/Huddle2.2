# backend/config.py
"""
Configuration module for Huddle API with security-first defaults
"""
import os
from pathlib import Path
from typing import List
import sys

ROOT_DIR = Path(__file__).parent.parent
ENV_FILE = ROOT_DIR / ".env"

def get_required_env(key: str, error_msg: str = None) -> str:
    """Get required environment variable or fail with clear error message."""
    value = os.environ.get(key)
    if not value:
        error = error_msg or f"CRITICAL: {key} environment variable must be set"
        print(f"\n{'='*70}\n{error}\n{'='*70}\n", file=sys.stderr)
        sys.exit(1)
    return value

def get_env(key: str, default: str = None) -> str:
    """Get optional environment variable with default."""
    return os.environ.get(key, default)

# ── Environment Detection ────────────────────────────────────────────────────
ENV = get_env("ENV", "development")
IS_PRODUCTION = ENV == "production"
IS_DEVELOPMENT = ENV == "development"

# ── Database ──────────────────────────────────────────────────────────────────
MONGO_URL = get_required_env(
    "MONGO_URL",
    "CRITICAL: MONGO_URL must be set.\n"
    "  Local dev:  MONGO_URL=mongodb://localhost:27017\n"
    "  Railway:    set this in the Railway Variables panel\n"
    "  Docker:     set this in docker-compose.yml or .env"
)
DB_NAME = get_env("DB_NAME", "huddle")

# ── JWT Security ──────────────────────────────────────────────────────────────
if IS_PRODUCTION:
    JWT_SECRET = get_required_env(
        "JWT_SECRET",
        "CRITICAL: JWT_SECRET must be set in production!\n"
        "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(64))'"
    )
else:
    JWT_SECRET = get_env("JWT_SECRET", "dev-secret-key-NOT-FOR-PRODUCTION")

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = int(get_env("JWT_EXPIRATION_HOURS", "24"))

# ── CORS ──────────────────────────────────────────────────────────────────────
if IS_PRODUCTION:
    CORS_ORIGINS_RAW = get_required_env(
        "CORS_ORIGINS",
        "CRITICAL: CORS_ORIGINS must be explicitly set in production!\n"
        "Example: CORS_ORIGINS=https://huddle.app,https://www.huddle.app"
    )
    CORS_ORIGINS = [origin.strip() for origin in CORS_ORIGINS_RAW.split(",")]
else:
    # Development: allow localhost variations
    CORS_ORIGINS = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

# ── SMTP Email ────────────────────────────────────────────────────────────────
SMTP_HOST = get_env("SMTP_HOST", "")
SMTP_PORT = int(get_env("SMTP_PORT", "587"))
SMTP_USER = get_env("SMTP_USER", "")
SMTP_PASSWORD = get_env("SMTP_PASSWORD", "")
SMTP_FROM = get_env("SMTP_FROM", SMTP_USER)

# ── AWS S3 ────────────────────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID = get_env("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = get_env("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION = get_env("AWS_REGION", "us-east-1")
S3_BUCKET_NAME = get_env("S3_BUCKET_NAME", "huddle-attachments")
S3_BUCKET_URL = get_env("S3_BUCKET_URL", f"https://{S3_BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com")

# Enable S3 only if credentials are provided
USE_S3_STORAGE = bool(AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY)

# ── App Config ────────────────────────────────────────────────────────────────
APP_URL = get_env("APP_URL", "http://localhost:8000")
API_VERSION = "2.3"

# ── Rate Limiting ─────────────────────────────────────────────────────────────
RATE_LIMIT_ENABLED = get_env("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_PER_MINUTE = int(get_env("RATE_LIMIT_PER_MINUTE", "60"))
RATE_LIMIT_AUTH_PER_MINUTE = int(get_env("RATE_LIMIT_AUTH_PER_MINUTE", "5"))

# ── File Upload Limits ────────────────────────────────────────────────────────
MAX_PHOTO_SIZE_MB = int(get_env("MAX_PHOTO_SIZE_MB", "10"))
MAX_OCR_SIZE_MB = int(get_env("MAX_OCR_SIZE_MB", "15"))
MAX_VOICE_SIZE_MB = int(get_env("MAX_VOICE_SIZE_MB", "25"))

# ── Timer Benchmark ───────────────────────────────────────────────────────────
MANUAL_DEBRIEF_SECONDS = int(get_env("MANUAL_DEBRIEF_SECONDS", "870"))  # 14.5 min

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL = get_env("LOG_LEVEL", "INFO")

# Print configuration summary on startup (safe - no secrets)
if __name__ == "__main__":
    print(f"""
Huddle API Configuration Summary
{'='*70}
Environment:          {ENV}
Database:             {DB_NAME} (MongoDB)
CORS Origins:         {', '.join(CORS_ORIGINS)}
JWT Expiration:       {JWT_EXPIRATION_HOURS}h
S3 Storage:           {'✅ Enabled' if USE_S3_STORAGE else '❌ Disabled (using MongoDB)'}
SMTP Email:           {'✅ Configured' if SMTP_HOST else '❌ Not configured'}
Rate Limiting:        {'✅ Enabled' if RATE_LIMIT_ENABLED else '❌ Disabled'}
App URL:              {APP_URL}
API Version:          {API_VERSION}
{'='*70}
""")
