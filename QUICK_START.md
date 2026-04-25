# Quick Start Guide

## Current Status
✅ **Frontend**: Running on http://localhost:3000
✅ **Backend**: Running on http://localhost:8000
❌ **Databases**: Not available (requires Docker)

## Access the Application

### Frontend
Open your browser and go to: **http://localhost:3000**

### Backend API Documentation
Open your browser and go to: **http://localhost:8000/docs**

### Demo Credentials
```
Email: demo@shop.com
Password: Demo@123
```

## What's Running

### Process 1: Frontend (Terminal ID: 3)
- React + Vite development server
- Tailwind CSS styling
- WebSocket support for real-time chat

### Process 2: Backend (Terminal ID: 5)
- FastAPI REST API
- LangGraph agent orchestration
- JWT authentication
- Rate limiting
- Prometheus metrics

## Limitations Without Docker

The application is running but has limited functionality:

### ✅ Working
- UI rendering and navigation
- API endpoint structure
- Form validation
- API documentation

### ❌ Not Working
- Data persistence (no PostgreSQL)
- Caching (no Redis)
- AI features (no Ollama)
- Conversation storage (no MongoDB)
- Background tasks (no Celery)

## To Enable Full Features

### Option 1: Install Docker (Recommended)

1. **Download Docker Desktop** from https://www.docker.com/products/docker-desktop

2. **Start services**:
   ```bash
   docker compose -f ai-shopping-assistant/docker-compose.yml up -d postgres redis mongo ollama
   ```

3. **Pull Ollama model**:
   ```bash
   docker exec shopping-assistant-ollama ollama pull llama3.1:8b
   ```

4. **Restart backend** (if needed):
   - Stop current backend process
   - Run: `uvicorn app.main:app --reload` in `ai-shopping-assistant/`

### Option 2: Install Services Locally

Install and run separately:
- PostgreSQL 16
- Redis 7
- MongoDB 7
- Ollama

Then update `.env` with local connection strings.

## Stopping the Application

### Stop Frontend
```powershell
Stop-Process -Name "node" -Force
```

### Stop Backend
```powershell
Stop-Process -Name "python" -Force
```

### Stop All
```powershell
Get-Process | Where-Object {$_.ProcessName -like "*node*" -or $_.ProcessName -like "*python*"} | Stop-Process -Force
```

## Restarting the Application

### Restart Frontend
```bash
cd ai-shopping-assistant/frontend
npm run dev
```

### Restart Backend
```bash
cd ai-shopping-assistant
uvicorn app.main:app --reload
```

## Project Structure

```
ai-shopping-assistant/
├── app/                    # Backend code
│   ├── agents/            # AI agent workflows
│   ├── api/               # REST API routes
│   ├── core/              # Configuration
│   ├── db/                # Database models
│   ├── schemas/           # Request/response models
│   ├── services/          # Business logic
│   └── main.py            # FastAPI app
├── frontend/              # React frontend
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── hooks/        # Custom hooks
│   │   ├── lib/          # Utilities
│   │   └── App.tsx       # Main app
│   └── package.json      # Dependencies
├── docker-compose.yml    # Service definitions
├── requirements.txt      # Python dependencies
└── .env                  # Environment config
```

## Key Endpoints

### Frontend
- `http://localhost:3000/` - Main app
- `http://localhost:3000/login` - Login page
- `http://localhost:3000/products` - Product catalog
- `http://localhost:3000/cart` - Shopping cart
- `http://localhost:3000/chat` - AI chat

### Backend API
- `http://localhost:8000/docs` - Swagger UI
- `http://localhost:8000/redoc` - ReDoc
- `http://localhost:8000/health` - Health check
- `http://localhost:8000/api/auth/login` - Login
- `http://localhost:8000/api/products` - Products
- `http://localhost:8000/api/cart` - Cart
- `http://localhost:8000/api/chat` - Chat

## Environment Variables

Key variables in `.env`:
```
APP_PORT=8000
FRONTEND_URL=http://localhost:3000
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/shopping_assistant
REDIS_URL=redis://localhost:6379/0
MONGO_URL=mongodb://localhost:27017
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
JWT_SECRET_KEY=change-this-secret-key
```

## Troubleshooting

### Port Already in Use
```powershell
# Find process using port 3000
Get-NetTCPConnection -LocalPort 3000 | Select-Object OwningProcess

# Find process using port 8000
Get-NetTCPConnection -LocalPort 8000 | Select-Object OwningProcess

# Kill process by ID
Stop-Process -Id <PID> -Force
```

### Frontend Not Loading
1. Check http://localhost:3000
2. Open browser console (F12)
3. Check for errors
4. Verify npm process: `Get-Process | grep node`

### Backend Not Responding
1. Check http://localhost:8000/docs
2. Check backend logs in Terminal ID 5
3. Verify Python process: `Get-Process | grep python`

### Database Connection Errors
These are expected without Docker. Start Docker services to fix.

## Next Steps

1. **Explore the UI** at http://localhost:3000
2. **Check API docs** at http://localhost:8000/docs
3. **Install Docker** to enable full features
4. **Start database services** with docker-compose
5. **Test AI features** with Ollama

## Support

For detailed information, see:
- `EXECUTION_GUIDE.md` - Full execution instructions
- `PROJECT_STATUS.md` - Current status and limitations
- `README.md` - Project overview
