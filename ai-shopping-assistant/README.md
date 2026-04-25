# AI-Powered Intelligent Shopping Assistant

Production-oriented full-stack MVP for an e-commerce shopping assistant with:

- FastAPI backend
- React + Tailwind frontend
- LangGraph multi-agent orchestration
- Ollama local LLM integration
- LiteLLM abstraction configured for local Ollama
- PostgreSQL, Redis, MongoDB
- FAISS-based semantic search
- Celery background tasks

## Demo credentials

- Email: `demo@shop.com`
- Password: `Demo@123`

## Quick start

1. Copy `.env.example` to `.env`
2. Start dependencies with `docker compose up -d postgres redis mongo ollama`
3. Pull the Ollama model: `ollama pull llama3.1:8b`
4. Install backend dependencies: `pip install -r requirements.txt`
5. Run backend: `uvicorn app.main:app --reload`
6. Install frontend dependencies in `frontend/`: `npm install`
7. Run frontend: `npm run dev`
