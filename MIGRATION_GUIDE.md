# Huddle v2.2 → v2.3 Migration Guide

**Version:** 2.3
**Date:** 2026-03-23
**Migration Time:** ~30 minutes
**Downtime Required:** Optional (0-downtime possible)

---

## 🎯 What's New in v2.3

### Critical Security Fixes
- ✅ **Mandatory JWT_SECRET**: No more default secrets - production deploys now fail-fast if not set
- ✅ **Strict CORS**: No wildcard origins in production
- ✅ **Rate Limiting**: Protects auth endpoints from brute force attacks
- ✅ **Secure Configuration Module**: `backend/config.py` with environment-aware validation

### Major Features
- 📦 **S3 Photo Storage**: Migrated from MongoDB base64 to AWS S3 (with MongoDB fallback)
- 🧪 **Comprehensive Testing**: 40+ tests covering auth, work orders, compliance, and attachments
- 📱 **Offline PWA Mode**: Service worker with background sync for FSEs with poor reception
- 🔄 **IndexedDB Storage**: Local-first work order creation with automatic cloud sync

### Infrastructure Improvements
- 📋 **Dependency Management**: `requirements.txt` and `package.json` now included
- 🚀 **Updated Deployment Configs**: Railway, Render, and Docker improvements
- 📊 **Storage Abstraction**: Unified `StorageService` class handles S3/MongoDB transparently

---

## 📋 Pre-Migration Checklist

### 1. Backup Your Data
```bash
# Backup MongoDB database
mongodump --uri="$MONGO_URL" --db=huddle --out=./backup-$(date +%Y%m%d)

# Verify backup
ls -lh backup-*/huddle/
```

### 2. Review Current Environment
```bash
# Check current env vars (DO NOT output secrets!)
echo "MONGO_URL is set: $([ -n "$MONGO_URL" ] && echo 'YES' || echo 'NO')"
echo "JWT_SECRET is set: $([ -n "$JWT_SECRET" ] && echo 'YES' || echo 'NO')"
echo "CORS_ORIGINS: $CORS_ORIGINS"
```

### 3. Prepare AWS S3 (Recommended for Production)
```bash
# Create S3 bucket
aws s3 mb s3://huddle-attachments --region us-east-1

# Set bucket CORS policy
aws s3api put-bucket-cors --bucket huddle-attachments --cors-configuration file://s3-cors.json
```

**s3-cors.json:**
```json
{
  "CORSRules": [
    {
      "AllowedOrigins": ["https://yourdomain.com"],
      "AllowedMethods": ["GET", "PUT", "POST"],
      "AllowedHeaders": ["*"],
      "MaxAgeSeconds": 3000
    }
  ]
}
```

---

## 🚀 Migration Steps

### Step 1: Update Code

```bash
# Pull latest code
git pull origin main

# Or download release
wget https://github.com/yourusername/huddle/archive/v2.3.tar.gz
tar -xzf v2.3.tar.gz
cd huddle-2.3
```

### Step 2: Install New Dependencies

#### Backend
```bash
cd backend
pip install -r requirements.txt

# Verify critical packages
python -c "import slowapi, boto3; print('✅ Dependencies OK')"
```

#### Frontend
```bash
cd frontend
npm install

# Verify PWA dependencies
npm list idb workbox-window
```

### Step 3: Update Environment Variables

#### Generate New JWT Secret (if not set)
```bash
python -c 'import secrets; print(secrets.token_urlsafe(64))'
# Copy output to your .env file
```

#### Update .env File
```bash
# Copy example and fill in values
cp .env.example .env
nano .env
```

**Required Changes:**
```bash
# OLD (v2.2)
JWT_SECRET=huddle-secret-key-change-in-production  # ❌ INSECURE
CORS_ORIGINS=*                                      # ❌ INSECURE

# NEW (v2.3)
JWT_SECRET=<output from secrets.token_urlsafe(64)> # ✅ SECURE
CORS_ORIGINS=https://yourdomain.com                # ✅ SECURE
```

**New Optional Variables:**
```bash
# S3 Storage (highly recommended)
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
S3_BUCKET_NAME=huddle-attachments

# Rate Limiting
RATE_LIMIT_ENABLED=true
RATE_LIMIT_PER_MINUTE=60
RATE_LIMIT_AUTH_PER_MINUTE=5
```

### Step 4: Migrate Existing Photos to S3 (Optional but Recommended)

```bash
# Run migration script
cd backend
python scripts/migrate_photos_to_s3.py
```

**Migration Script** (`backend/scripts/migrate_photos_to_s3.py`):
```python
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import boto3
import base64
import os
from config import MONGO_URL, DB_NAME, S3_BUCKET_NAME, AWS_REGION

async def migrate_photos():
    """Migrate all base64 photos from MongoDB to S3."""
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]
    s3 = boto3.client('s3', region_name=AWS_REGION)

    photos = await db.photos.find({"storage_type": {"$ne": "s3"}}).to_list(10000)
    print(f"Found {len(photos)} photos to migrate")

    migrated = 0
    for photo in photos:
        try:
            # Decode base64 data
            image_data = base64.b64decode(photo['data'])

            # Upload to S3
            s3_key = f"photos/{photo['user_id']}/{photo['work_order_id']}/{photo['id']}_{photo['filename']}"
            s3.put_object(
                Bucket=S3_BUCKET_NAME,
                Key=s3_key,
                Body=image_data,
                ContentType='image/jpeg'
            )

            # Update MongoDB record
            await db.photos.update_one(
                {"id": photo['id']},
                {"$set": {
                    "storage_type": "s3",
                    "s3_key": s3_key,
                    "s3_bucket": S3_BUCKET_NAME
                }, "$unset": {"data": ""}}
            )

            migrated += 1
            print(f"✅ Migrated {photo['id']} ({migrated}/{len(photos)})")

        except Exception as e:
            print(f"❌ Failed to migrate {photo['id']}: {e}")

    print(f"\n✅ Migration complete: {migrated}/{len(photos)} photos migrated to S3")
    client.close()

if __name__ == "__main__":
    asyncio.run(migrate_photos())
```

### Step 5: Run Database Indexes (Performance Optimization)

```javascript
// Connect to MongoDB and run:
db.work_orders.createIndex({ "user_id": 1, "created_at": -1 });
db.work_orders.createIndex({ "serial_number": 1 });
db.work_orders.createIndex({ "status": 1 });
db.users.createIndex({ "email": 1 }, { unique: true });
db.photos.createIndex({ "work_order_id": 1 });
db.photos.createIndex({ "user_id": 1 });
```

**Or use script:**
```bash
cd backend
python scripts/create_indexes.py
```

### Step 6: Run Tests

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=.

# Should see:
# test_auth.py::TestAuthentication::test_user_registration_success PASSED
# test_auth.py::TestAuthentication::test_jwt_token_structure PASSED
# test_work_orders.py::TestWorkOrderCRUD::test_create_work_order_success PASSED
# ... 40+ tests ...
# ========== 42 passed in 12.34s ==========
```

### Step 7: Deploy

#### Option A: Railway (Zero-Downtime)
```bash
# Railway auto-detects changes and deploys
git add .
git commit -m "Upgrade to v2.3 - Security fixes and offline mode"
git push railway main

# Monitor deployment
railway logs
```

#### Option B: Render
```bash
git push origin main
# Render auto-deploys from GitHub

# Or manual:
render deploy
```

#### Option C: Docker
```bash
# Build new image
docker build -t huddle:2.3 -f Dockerfile.deploy .

# Stop old container (brief downtime)
docker stop huddle-api
docker rm huddle-api

# Start new container
docker run -d \
  --name huddle-api \
  --env-file .env \
  -p 8000:8000 \
  huddle:2.3

# Verify
docker logs huddle-api
curl http://localhost:8000/api/health
```

### Step 8: Verify Deployment

```bash
# Check health endpoint
curl https://yourdomain.com/api/health

# Expected response:
{
  "status": "healthy",
  "service": "huddle-api",
  "version": "2.3",
  "capabilities": {
    "ocr_barcode": true,
    "ocr_text": true,
    "pdf_generation": true,
    "qr_codes": true,
    "email_smtp": true
  }
}
```

#### Test Critical Endpoints
```bash
# Test rate limiting
for i in {1..6}; do
  curl -X POST https://yourdomain.com/api/auth/login \
    -H "Content-Type: application/json" \
    -d '{"email":"test@test.com","password":"wrong"}'
done
# 6th request should return 429 Rate Limit Exceeded

# Test CORS (should reject unauthorized origins)
curl -H "Origin: https://evil.com" https://yourdomain.com/api/health
# Should not have Access-Control-Allow-Origin header
```

---

## 🔧 Troubleshooting

### Issue: "CRITICAL: JWT_SECRET must be set"

**Cause:** No JWT_SECRET in environment
**Fix:**
```bash
# Generate secret
JWT_SECRET=$(python -c 'import secrets; print(secrets.token_urlsafe(64))')

# Set in environment
export JWT_SECRET="$JWT_SECRET"

# Or add to .env
echo "JWT_SECRET=$JWT_SECRET" >> .env
```

### Issue: "CRITICAL: CORS_ORIGINS must be set"

**Cause:** No CORS_ORIGINS in production environment
**Fix:**
```bash
# Set your actual domain
export CORS_ORIGINS="https://yourdomain.com,https://www.yourdomain.com"
```

### Issue: S3 Upload Fails - "Access Denied"

**Cause:** IAM permissions incorrect
**Fix:**
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::huddle-attachments/*"
    }
  ]
}
```

### Issue: Service Worker Not Registering

**Cause:** HTTPS required for PWA (except localhost)
**Fix:**
- Deploy to HTTPS domain
- Or test on `localhost`
- Check browser console for errors

### Issue: Offline Mode Not Working

**Cause:** IndexedDB not initialized
**Fix:**
```javascript
// In browser console
import { initDB, getOfflineStats } from './utils/offlineDB.js';
await initDB();
await getOfflineStats();
```

---

## 📊 Post-Migration Validation

### 1. Security Audit
```bash
# Run security checks
cd backend
bandit -r . -ll

# Check for exposed secrets
git secrets --scan
```

### 2. Performance Testing
```bash
# Load test (requires Apache Bench)
ab -n 1000 -c 10 https://yourdomain.com/api/health

# Monitor database performance
mongotop 5
```

### 3. User Acceptance Testing
- [ ] Create new user account
- [ ] Login with existing credentials
- [ ] Create work order offline (airplane mode)
- [ ] Go online and verify sync
- [ ] Upload photo (verify S3 storage)
- [ ] Generate PDF
- [ ] Send email debrief
- [ ] Test on mobile device

---

## 🔄 Rollback Procedure (if needed)

```bash
# 1. Stop new version
docker stop huddle-api

# 2. Restore old version
docker run -d --name huddle-api \
  --env-file .env.v2.2 \
  -p 8000:8000 \
  huddle:2.2

# 3. Restore MongoDB backup (if data issues)
mongorestore --uri="$MONGO_URL" --db=huddle ./backup-YYYYMMDD/huddle/

# 4. Verify
curl http://localhost:8000/api/health
```

---

## 📞 Support

**Issues?** Open a ticket: https://github.com/yourusername/huddle/issues
**Slack:** #huddle-support
**Email:** support@huddle.app

---

## 🎉 Migration Complete!

Your Huddle instance is now running v2.3 with:
- ✅ Enhanced security (no more default secrets!)
- ✅ S3 photo storage (scalable & fast)
- ✅ Offline PWA mode (works in poor reception)
- ✅ Comprehensive testing (40+ automated tests)
- ✅ Rate limiting (protected from abuse)

**Next Steps:**
1. Monitor error logs for 24 hours
2. Enable monitoring/alerting (Sentry, DataDog)
3. Train FSEs on offline mode
4. Plan Phase 3 features (ISO 13485 templates)
