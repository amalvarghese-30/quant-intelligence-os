# Quant Intelligence OS
**Quantitative Trading, Market Research & Intelligence Platform**

Quant Intelligence OS is a zero-cost, open-source quantitative research and paper-trading workstation combining Indian (NSE, BSE, MCX) and international market analytics, a dedicated Crude Oil Workstation, Options & Derivatives pricing (Black-76, Black-Scholes, Bachelier), Strategy Backtesting, Global Macro/News/Climate intelligence, Local Ollama AI synthesis, and a full Virtual Money Paper Trading simulator.

## Strict Zero-Cost & Paper-Mode Guarantees
- **Zero Paid Dependencies**: Uses `yfinance`, `Stooq`, `FRED` public CSV/API, `World Bank`, `CFTC COT`, `EIA` (optional free key), `GDELT`, public regulatory RSS, `Open-Meteo` (non-commercial), `GDACS`, and local `Ollama`.
- **Honest Data Freshness**: Every quote displays `live`, `delayed`, `eod`, `historical`, `stale`, or `unavailable`. Never fabricates live prices or historical option chains.
- **Strict Paper Isolation**: `TRADING_MODE=paper` and `LIVE_TRADING_ENABLED=false` are enforced at the API and engine level.

## Architecture
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy (Async SQLite / PostgreSQL), DuckDB + Parquet, SciPy, NumPy, Pandas.
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons.
- **AI**: Local Ollama (`127.0.0.1:11434`) with deterministic evidence fallback when offline.

## Quick Start (Local Development)
1. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
2. Backend:
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # or .\venv\Scripts\activate on Windows
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 4008
   ```
3. Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. Run tests:
   ```bash
   pytest tests/ -v
   ```

## Docker Deployment (Isolated)
```bash
cd deploy
docker compose up -d --build
```
Exposes frontend on `127.0.0.1:3008` and backend on `127.0.0.1:4008`.
