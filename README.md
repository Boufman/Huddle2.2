
Action: file_editor create /app/README.md --file-text "# Huddle - FSE Debrief Tool

> **The iTunes of FSE data entry** - Digitize biomedical equipment service debriefs in minutes, not hours.

![Huddle](https://img.shields.io/badge/Version-2.1-blue) ![AS/NZS 3551](https://img.shields.io/badge/AS%2FNZS%203551-Compliant-green) ![Mobile First](https://img.shields.io/badge/Mobile-First-orange)

## What is Huddle?

Huddle transforms how Field Service Engineers (FSEs) document equipment maintenance. Instead of 15+ minutes of manual data entry, capture everything in under 3 minutes with:

- **📸 Barcode + OCR Scanning** - Snap a photo, auto-fill the form
- **🧠 ML Smart-Fill** - Learns from your history to suggest parts, notes, risk levels
- **✅ AS/NZS 3551 Compliance** - Built-in checklist ensures audit-ready documentation
- **✍️ Customer Signatures** - DocuSign-style sign-off on the spot
- **📧 Email Delivery** - Send PDF receipt to customer instantly
- **⏱️ Live Timer** - See exactly how much time you're saving

## Quick Start

### Option 1: Try it Now (Demo)
Visit: `https://clever-germain-5.preview.emergentagent.com`

### Option 2: Deploy Free (Railway/Render)

**Railway (Recommended):**
```bash
# 1. Fork this repo
# 2. Connect Railway to GitHub
# 3. Add MongoDB plugin (free)
# 4. Set environment variables:
#    - MONGO_URL: (from Railway MongoDB plugin)
#    - DB_NAME: huddle
#    - JWT_SECRET: (generate a random string)
#    - APP_URL: https://your-app.up.railway.app
#    - REACT_APP_BACKEND_URL: https://your-app.up.railway.app
```

**Render:**
```bash
# 1. Fork this repo
# 2. Connect Render to GitHub
# 3. Use render.yaml blueprint
# 4. Add MongoDB Atlas free tier connection string
```

### Option 3: Local Development
```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn server:app --reload --port 8001

# Frontend
cd frontend
yarn install
yarn start
```

## Features

### Core Flow
1. **Scan** - Capture equipment barcode/label with phone camera
2. **Structure** - Add problem description, work performed, parts used
3. **Comply** - Check AS/NZS 3551 requirements
4. **Sign** - Customer signature confirmation
5. **Export** - PDF, JSON (native or ServiceMax FSM format)

### Artifacts Produced
| Format | Use Case |
|--------|----------|
| **Native JSON** | Your internal systems, data backup |
| **ServiceMax FSM JSON** | Direct import to ServiceMax (via Selenium automation) |
| **Professional PDF** | Customer receipt, audit trail, email delivery |
| **CSV Export** | Batch reporting, Excel analysis |

### Integrations
- **ServiceMax** - FSM JSON export compatible
- **Email** - Send PDF receipts to customers
- **QR Codes** - Verification and sharing

## Tech Stack

- **Frontend**: React 19, Tailwind CSS, Shadcn UI
- **Backend**: FastAPI, Pydantic, JWT auth
- **Database**: MongoDB
- **OCR**: pyzbar (barcodes) + Tesseract (text)
- **ML**: scikit-learn (TF-IDF + KNN smart-fill)
- **PDF**: ReportLab

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/register` | POST | Create account |
| `/api/auth/login` | POST | Get JWT token |
| `/api/workorders` | GET/POST | List/Create WOs |
| `/api/workorders/{id}/signature` | POST | Add customer signature |
| `/api/workorders/{id}/pdf` | GET | Generate PDF |
| `/api/workorders/{id}/send-email` | POST | Email to customer |
| `/api/ocr/scan` | POST | Scan image for barcodes/text |
| `/api/smartfill/suggest` | POST | Get ML suggestions |
| `/api/verify/{id}` | GET | Public WO verification |

## Environment Variables

```env
# Backend
MONGO_URL=mongodb://localhost:27017
DB_NAME=huddle
JWT_SECRET=your-secret-key
APP_URL=https://your-app.com

# Frontend
REACT_APP_BACKEND_URL=https://your-app.com
```

## Roadmap

### Phase 1 (Current) ✅
- [x] React + FastAPI rewrite
- [x] Barcode + OCR scanning
- [x] AS/NZS 3551 compliance
- [x] ML smart-fill
- [x] Customer signatures
- [x] PDF export
- [x] Email delivery
- [x] Live timer

### Phase 2 (Next)
- [ ] Stripe subscriptions (Pro tier)
- [ ] Voice-to-debrief (speech recognition)
- [ ] Offline PWA mode
- [ ] ServiceMax direct API push

### Phase 3 (Future)
- [ ] Equipment fingerprint database
- [ ] Community WO templates
- [ ] Team dashboard
- [ ] ISO 13485 / FDA 21 CFR Part 11 templates

## License

MIT License - Free to use, modify, and distribute.

## Support

- **Issues**: GitHub Issues
- **Email**: support@huddle.app
- **Demo**: https://clever-germain-5.preview.emergentagent.com

---

Built with ❤️ for Field Service Engineers who deserve better tools.
"
Observation: Overwrite successful: /app/README.md