# ReceiptsAI

A digital receipt management platform that connects to payment terminals, automatically captures transaction data, generates PDF receipts with QR codes, and provides customers a mobile app to collect and manage their receipts.

## Overview

When a customer makes a payment at a connected Point-of-Sale terminal, ReceiptsAI automatically:

1. Receives the payment via webhook
2. Fetches full transaction details from the POS provider
3. Generates a branded PDF receipt
4. Creates a unique QR code for the receipt
5. Lets the customer scan the QR code to instantly view/download their receipt
6. Saves the receipt to the customer's account in the mobile app

---

## Architecture

The project consists of three main components:

```
receiptsai/
├── backend/          # Python/FastAPI REST API
├── ReceiptsAI/       # React Native iOS mobile app
└── supabase/         # Supabase project config (auth, storage)
```

### Backend (`/backend`)

- **FastAPI** with async SQLAlchemy (PostgreSQL)
- **Redis** for token blacklisting and password reset tokens
- **Supabase Storage** for PDF receipt hosting
- **ReportLab** for PDF generation
- **Square SDK** for POS integration

### Mobile App (`/ReceiptsAI`)

- **React Native 0.75** (iOS)
- **React Navigation** for tab and stack navigation
- **Zustand** for auth state management
- **TanStack Query** for server state and pagination
- **Vision Camera** for QR code scanning

### Infrastructure

- Docker Compose for local development (PostgreSQL 16, Redis 7, FastAPI)
- GitHub Actions CI (linting with ruff, tests with pytest)
- Supabase for auth and file storage

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker and Docker Compose
- Xcode (for iOS)
- A Square developer account

### Local Development

**1. Start backend services:**

```bash
docker-compose up -d
```

This starts PostgreSQL, Redis, and the FastAPI backend.

**2. Run database migrations:**

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
```

**3. Set environment variables:**

Copy `.env.local` (see `.env` for required keys) and fill in:
- `DATABASE_URL` — PostgreSQL connection string
- `REDIS_URL` — Redis connection string
- `SUPABASE_URL` / `SUPABASE_KEY` — Supabase project credentials
- `SQUARE_APP_ID` / `SQUARE_APP_SECRET` — Square OAuth app credentials
- `JWT_SECRET` — Secret for signing JWT tokens

**4. Run the backend:**

```bash
cd backend
uvicorn app.main:app --reload
```

**5. Run the mobile app:**

```bash
cd ReceiptsAI
npm install
npx pod-install ios
npx react-native run-ios
```

---

## API Endpoints

### Auth (`/api/v1/auth`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/register` | Create account with email/password |
| `POST` | `/login` | Login, returns JWT access + refresh tokens |
| `POST` | `/refresh` | Refresh access token |
| `POST` | `/logout` | Blacklist current token |
| `POST` | `/apple` | Sign in with Apple |
| `POST` | `/password-reset/request` | Request password reset token |
| `POST` | `/password-reset/confirm` | Reset password with token |

### Receipts (`/api/v1/receipts`)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | List receipts for authenticated user (paginated) |
| `GET` | `/{receipt_id}` | Get receipt by ID |
| `GET` | `/token/{token}` | Get receipt by public QR token (no auth required) |
| `POST` | `/claim/{token}` | Claim a receipt to authenticated user's account |
| `GET` | `/{receipt_id}/pdf` | Download PDF receipt |

### Merchants (`/api/v1/merchants`)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/connect` | Start Square OAuth flow |
| `GET` | `/callback` | Handle Square OAuth callback |
| `GET` | `/` | Get merchant info for authenticated user |

### Webhooks (`/api/v1/webhooks`)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/square` | Receive Square payment webhooks |

---

## POS Provider Integration

### Square (Implemented)

- Full OAuth flow for merchant onboarding
- Webhook verification using HMAC-SHA256 signature
- Payment detail fetching via Square API
- Location and terminal device tracking

### Stripe, Clover (Planned)

The provider architecture (`backend/app/services/providers/`) is designed to support multiple POS systems. The abstract base class (`base.py`) and registry (`registry.py`) are in place — Stripe and Clover integrations are defined but not yet implemented.

---

## Project Progress

### Completed

- **Authentication**
  - Email/password registration and login
  - Apple Sign-In
  - JWT access and refresh tokens
  - Token blacklisting on logout
  - Password reset via email token

- **Receipt Pipeline**
  - Webhook ingestion and Square signature verification
  - Payment data fetching and normalization
  - Receipt and line item creation in PostgreSQL
  - PDF generation (merchant name, line items, totals, tax, tip) via ReportLab
  - PDF upload to Supabase Storage with public URL
  - Unique QR token per receipt for public sharing

- **Merchant Onboarding**
  - Square OAuth authorization and token storage
  - Location and terminal device sync
  - Basic merchant setup HTML page

- **Mobile App**
  - Authentication screens (login, register)
  - Receipt list with pagination
  - Receipt detail view (line items, payment card info, PDF link)
  - QR code scanner to look up receipts
  - Settings screen with logout

- **Infrastructure**
  - Docker Compose local dev environment
  - Alembic database migrations
  - Rate limiting (SlowAPI)
  - CORS configuration
  - GitHub Actions CI pipeline

### In Progress / Partial

- **Terminal QR Display** — Infrastructure exists but the Square implementation for pushing QR codes directly to the terminal display is stubbed out and not yet wired end-to-end
- **Merchant Dashboard** — Basic HTML page exists for OAuth; a full merchant portal (view transactions, manage settings) is not yet built

### Planned / Not Yet Started

- Android support (currently iOS only)
- Stripe POS provider
- Clover POS provider
- Receipt search and filtering
- Receipt categories and tags
- Expense analytics and reporting
- CSV/spreadsheet export
- Email delivery of receipts
- Receipt email notifications
- Multi-currency support (currently USD only)
- User profile editing
- Push notifications
- Production deployment configuration (Kubernetes, Terraform, etc.)

---

## Development Notes

### Running Tests

```bash
cd backend
pytest
```

### Linting

```bash
cd backend
ruff check .
```

### Demo Script

`demo.sh` walks through the full end-to-end flow using Square's sandbox environment — creating a test payment, waiting for the webhook, and opening the generated receipt in a browser.

```bash
chmod +x demo.sh
./demo.sh
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend API | FastAPI, Python 3.11 |
| Database | PostgreSQL 16 (async via asyncpg) |
| ORM | SQLAlchemy 2.0 + Alembic |
| Cache / Token Store | Redis 7 |
| File Storage | Supabase Storage |
| PDF Generation | ReportLab |
| Mobile App | React Native 0.75 (iOS) |
| State Management | Zustand |
| Server State | TanStack Query |
| Auth | JWT (python-jose), Apple Sign-In |
| POS Integration | Square SDK |
| CI | GitHub Actions |
| Local Dev | Docker Compose |
