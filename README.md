# XAUUSD AI Trading Signal Platform

A production-grade, AI-powered XAUUSD (Gold) day trading **research and signal platform** built for professional use.

> **IMPORTANT DISCLAIMER:** This platform is for **research, education, and paper trading only**. It does NOT guarantee profits. Trading involves substantial risk of loss. Past performance of any strategy does not guarantee future results. Always test in paper trading before any live deployment.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Next.js Frontend (Port 3000)              │
│  Dashboard │ Signals │ Analytics │ Backtests │ Journal       │
└──────────────────────┬──────────────────────────────────────┘
                       │ REST + WebSocket
┌──────────────────────▼──────────────────────────────────────┐
│                   FastAPI Backend (Port 8000)                 │
│                                                               │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────┐  │
│  │  Strategy Engine │  │  ML Scorer       │  │ Risk Mgr   │  │
│  │  ─ Trend Follow  │  │  ─ XGBoost       │  │ ─ Max 1%   │  │
│  │  ─ Mean Rev      │  │  ─ Feature Eng   │  │ ─ Daily DD │  │
│  │  ─ Smart Money   │  │  ─ Walk-Forward  │  │ ─ Cooldown │  │
│  │  ─ Volatility    │  │    Training      │  │ ─ ATR Size │  │
│  │  ─ Momentum      │  └──────────────────┘  └────────────┘  │
│  └─────────────────┘                                          │
│                                                               │
│  ┌─────────────────┐  ┌──────────────────┐  ┌────────────┐  │
│  │  Market Data     │  │  Backtesting     │  │  Celery    │  │
│  │  ─ OANDA        │  │  ─ Walk-Forward  │  │  Workers   │  │
│  │  ─ TwelveData   │  │  ─ Monte Carlo   │  │  (Tasks)   │  │
│  │  ─ AlphaVantage │  │  ─ Realistic fills│  └────────────┘  │
│  │  ─ Synthetic    │  └──────────────────┘                    │
│  └─────────────────┘                                          │
└─────────────────────────────────────────────────────────────┘
                       │
         ┌─────────────┴────────────┐
         │                          │
┌────────▼──────┐         ┌────────▼──────┐
│  PostgreSQL   │         │    Redis       │
│  (signals,    │         │  (cache,       │
│   trades,     │         │   celery,      │
│   backtests)  │         │   pub/sub)     │
└───────────────┘         └───────────────┘
```

---

## Trading Strategies

All strategies are **modular**, independently tested, and include documented limitations.

| Strategy | Best In | Fails In | Min RR |
|---|---|---|---|
| **Trend Following** | Strong trends, London/NY | Ranging markets | 1:2.0 |
| **Mean Reversion** | Ranging/ADX<28 | Strong trends | 1:1.5 |
| **Smart Money Concepts** | Institutional session opens | Asian session, strong trends | 1:2.0 |
| **Volatility Breakout** | London open, news days | Pre-news chop | 1:1.8 |
| **Momentum** | Mid-session continuation | Thin/overnight markets | 1:2.0 |

All strategies share:
- ATR-based dynamic stop losses (never fixed pip stops)
- Session filters (off-hours trades are blocked by default)
- Multi-timeframe confirmation
- ADX/regime filters

---

## Risk Management

```
Hard limits (enforced in code, not suggestions):
├── Max risk per trade:    0.25% / 0.5% / 1.0% (user-selectable)
├── Max daily drawdown:    3% (halt all trading for the day)
├── Max open positions:    3
├── Max trades per day:    10
├── Cooldown after SL:     30 minutes
├── Minimum RR ratio:      1:1.5
└── Volatility adjustment: reduces size when stop > 2.5x ATR
```

---

## Quick Start

### Prerequisites
- Docker & docker-compose
- (Optional) OANDA practice account for live data

### 1. Clone and configure
```bash
git clone <repo>
cd xauusd-trading-platform
cp .env.example .env
# Edit .env with your API keys
```

### 2. Start everything
```bash
docker-compose up -d
```

### 3. Access
- **Dashboard:** http://localhost:3000
- **API Docs:** http://localhost:8000/docs
- **API Health:** http://localhost:8000/health

---

## Without API Keys (Demo Mode)

The platform runs with **synthetic demo data** when no API keys are configured.
Demo mode is useful for:
- Testing the interface
- Verifying strategy logic
- Learning the platform

**Do NOT use synthetic data for real trading decisions.**

---

## Market Data Providers

Priority order (first available is used):

1. **OANDA** (best for live trading) — Practice account is free
2. **TwelveData** — Free tier: 800 req/day
3. **AlphaVantage** — Free tier: 25 req/day
4. **Synthetic Demo** — Random walk, not for trading

---

## ML Scoring System

The XGBoost signal scorer:
- Requires **200+ labeled signals** (with outcomes) to train
- Uses **walk-forward validation** only (no look-ahead)
- **Feature importances** are exposed in the UI
- Combines with rule-based scoring: `60% ML + 40% rule`
- Auto-retrains weekly via Celery background task

**Before ML model is trained:** Pure rule-based scoring is used.

To trigger manual retraining:
```bash
curl -X POST http://localhost:8000/api/v1/ml/train
```

---

## Backtesting

All backtests enforce:
- Realistic spread (default: 3 pips / $0.30 per oz)
- Slippage (default: 1 pip each way)
- Trade execution at NEXT bar open (no bar-close execution)
- Daily loss limit enforced during simulation
- Walk-forward: only out-of-sample results reported

**Monte Carlo simulation** randomizes trade sequence to estimate path-dependency and probability of ruin.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, TradingView Lightweight Charts, Recharts |
| State | Zustand, React Query |
| Backend | Python FastAPI, asyncpg |
| Task Queue | Celery + Redis |
| Database | PostgreSQL 16 |
| Cache | Redis 7 |
| ML | XGBoost, scikit-learn, pandas, numpy |
| Auth | JWT (access + refresh tokens) |
| Deployment | Docker, docker-compose, Nginx |

---

## Project Structure

```
xauusd-trading-platform/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # REST routes
│   │   ├── api/websocket.py    # Live data WS
│   │   ├── core/               # Config, security, logging
│   │   ├── db/                 # DB + Redis
│   │   ├── models/             # SQLAlchemy models
│   │   ├── schemas/            # Pydantic schemas
│   │   ├── services/
│   │   │   ├── market_data/    # OANDA/TwelveData/AlphaVantage
│   │   │   ├── strategy/       # 5 strategy modules
│   │   │   ├── ml/             # XGBoost scorer
│   │   │   ├── risk/           # Risk manager
│   │   │   └── backtesting/    # Backtest engine
│   │   └── workers/            # Celery tasks
│   └── alembic/                # DB migrations
├── frontend/
│   └── src/
│       ├── app/                # Next.js pages
│       ├── components/         # UI components
│       ├── hooks/              # Custom hooks (WS, etc.)
│       ├── lib/                # API client, utils
│       ├── store/              # Zustand store
│       └── types/              # TypeScript types
├── docker/                     # Dockerfiles, nginx
├── scripts/                    # Setup scripts
└── docker-compose.yml
```

---

## Development

```bash
# Backend only
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend only
cd frontend
npm install
npm run dev

# Celery worker
cd backend
celery -A app.workers.tasks worker --loglevel=info

# Celery beat (scheduler)
cd backend
celery -A app.workers.tasks beat --loglevel=info
```

---

## Known Limitations & Honest Notes

1. **Strategy performance is NOT guaranteed.** Backtests are NOT forward performance.
2. **ML model needs data to be useful.** The first 200 signals are rule-scored only.
3. **Spread/slippage estimates are approximations.** Real execution will vary by broker.
4. **No order flow or level 2 data.** Institutional-grade analysis requires real L2 data.
5. **Macro filter is not live.** Economic calendar integration is stubbed — add a data source for production use.
6. **DXY correlation is not implemented live.** Conceptually referenced but requires separate data feed.

---

## License

For research and educational use. Not licensed for commercial signal selling or live trading services.
