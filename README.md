# ARIA — Agentic Research Intelligence Assistant

## Quick Start

### Backend
```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — set LLM_PROVIDER=mock to run without API keys

# Start server
uvicorn src.backend.main:app --reload --port 8000
```

### Frontend
```bash
cd src/frontend
npm install
npm run dev   # runs on http://localhost:3000
```

### Run tests
```bash
pip install pytest pytest-asyncio
pytest evaluation/ -v
```

## Architecture
See `ARCHITECTURE.md` for the full system diagram.

## Environment Variables
See `.env.example` for all configuration options.
All providers fall back to **mock mode** automatically if API keys are absent.
