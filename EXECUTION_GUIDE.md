# AI Shopping Assistant - Execution Guide

## Project Overview
This is a production-oriented full-stack AI shopping assistant with:
- **Backend**: FastAPI with LangGraph multi-agent orchestration
- **Frontend**: React + Tailwind CSS
- **LLM**: Ollama (local) with LiteLLM abstraction
- **Databases**: PostgreSQL, Redis, MongoDB
- **Search**: FAISS-based semantic search
- **Tasks**: Celery background jobs
- **Voice**: Whisper speech-to-text, gTTS text-to-speech

## Current Status
✅ **Completed**:
- Environment file (.env) created
- Frontend dependencies installed (npm packages)
- Python dependencies installed (pip packages)

❌ **Not Available** (requires Docker):
- PostgreSQL database
- Redis cache
- MongoDB
- Ollama LLM service

## Prerequisites to Run Fully

### Option 1: Using Docker (Recommended)
```bash
# Start all services
docker compose -f ai-shopping-assistant/docker-compose.yml up -d

# Pull the Ollama model
docker exec shopping-assistant-ollama ollama pull llama3.1:8b

# Run backend
cd ai-shopping-assistant
uvicorn app.main:app --reload

# In another terminal, run frontend
cd ai-shopping-assistant/frontend
npm run dev
```

### Option 2: Local Installation (Advanced)
You'll need to install and run separately:
1. **PostgreSQL 16** - Database
2. **Redis 7** - Cache
3. **MongoDB 7** - Document store
4. **Ollama** - Local LLM service

Then update `.env` with local connection strings.

## Demo Credentials
- **Email**: `demo@shop.com`
- **Password**: `Demo@123`

## Project Structure
```
ai-shopping-assistant/
├── app/
│   ├── agents/          # LangGraph multi-agent workflows
│   ├── api/             # FastAPI routes and dependencies
│   ├── core/            # Configuration, security, logging
│   ├── db/              # Database models and session
│   ├── schemas/         # Pydantic request/response models
│   ├── services/        # Business logic services
│   ├── tasks/           # Celery background tasks
│   └── main.py          # FastAPI app entry point
├── frontend/            # React + Vite + Tailwind
├── docker-compose.yml   # Service orchestration
├── Dockerfile           # Backend container
├── requirements.txt     # Python dependencies
└── .env                 # Environment variables
```

## Key Services

### Backend Services
- **FastAPI** (Port 8000): REST API with WebSocket support
- **Celery Worker**: Background task processing
- **LangGraph**: Multi-agent orchestration for shopping assistance

### Frontend
- **React + Vite** (Port 3000): Web UI
- **Tailwind CSS**: Styling

### External Services
- **PostgreSQL** (Port 5432): Primary database
- **Redis** (Port 6379): Cache and Celery broker
- **MongoDB** (Port 27017): Document store for conversations
- **Ollama** (Port 11434): Local LLM inference

## Features

### Phase 1-2: Core Shopping
- Product catalog with semantic search
- Shopping cart management
- Order processing
- Customer authentication

### Phase 3: Voice I/O
- Speech-to-text (Whisper)
- Text-to-speech (gTTS)
- Voice commands for shopping

### Phase 4: Personalization
- Behavior tracking
- A/B testing framework
- Bundle recommendations
- Abandoned cart detection

### Phase 5: Advanced
- Competitor monitoring
- Inventory alerts
- Image-based search (CLIP)
- Analytics dashboard

## Environment Variables
Key variables in `.env`:
- `DATABASE_URL`: PostgreSQL connection
- `REDIS_URL`: Redis connection
- `MONGO_URL`: MongoDB connection
- `OLLAMA_BASE_URL`: Ollama service URL
- `OLLAMA_MODEL`: Model to use (llama3.1:8b)
- `JWT_SECRET_KEY`: Authentication secret
- `FRONTEND_URL`: Frontend URL for CORS

## Next Steps

1. **Install Docker** if not already installed
2. **Run Docker services**:
   ```bash
   docker compose -f ai-shopping-assistant/docker-compose.yml up -d postgres redis mongo ollama
   ```
3. **Pull Ollama model**:
   ```bash
   docker exec shopping-assistant-ollama ollama pull llama3.1:8b
   ```
4. **Start backend**:
   ```bash
   cd ai-shopping-assistant
   uvicorn app.main:app --reload
   ```
5. **Start frontend** (in another terminal):
   ```bash
   cd ai-shopping-assistant/frontend
   npm run dev
   ```
6. **Access the application**:
   - Frontend: http://localhost:3000
   - API Docs: http://localhost:8000/docs
   - Login with demo@shop.com / Demo@123

## Troubleshooting

### Port Already in Use
- Backend (8000): `lsof -i :8000` or `netstat -ano | findstr :8000`
- Frontend (3000): `lsof -i :3000` or `netstat -ano | findstr :3000`

### Database Connection Issues
- Verify PostgreSQL is running: `psql -U postgres -d shopping_assistant`
- Check Redis: `redis-cli ping`
- Check MongoDB: `mongosh`

### Ollama Model Not Found
```bash
docker exec shopping-assistant-ollama ollama list
docker exec shopping-assistant-ollama ollama pull llama3.1:8b
```

### Python Dependencies Issues
```bash
pip install --upgrade pip
pip install -r requirements.txt --force-reinstall
```

## Testing
```bash
# Run backend tests
pytest tests/

# Run frontend tests
npm run test
```

## API Documentation
Once backend is running, visit: http://localhost:8000/docs

## Support
For issues, check:
1. Docker container logs: `docker logs <container-name>`
2. Backend logs: Check console output
3. Frontend console: Browser DevTools (F12)
