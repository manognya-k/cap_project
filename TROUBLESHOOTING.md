# Troubleshooting Guide

## ❌ "Failed to fetch" Error in Frontend

### Problem
The frontend shows "Failed to fetch" when trying to sign in.

### Root Cause
The backend cannot start because it's trying to connect to PostgreSQL, Redis, MongoDB, and other services that are not running.

**Error in backend logs:**
```
OSError: Multiple exceptions: [Errno 10061] Connect call failed ('::1', 5432, 0, 0), 
[Errno 10061] Connect call failed ('127.0.0.1', 5432)
ERROR: Application startup failed. Exiting.
```

This means PostgreSQL is not available on port 5432.

### Solution Options

#### Option 1: Install Docker and Start Services (Recommended)

This is the **easiest and recommended** solution:

1. **Install Docker Desktop**
   - Download from: https://www.docker.com/products/docker-desktop
   - Install and start Docker Desktop
   - Wait for Docker to fully start (check system tray icon)

2. **Start all required services**
   ```bash
   docker compose -f ai-shopping-assistant/docker-compose.yml up -d
   ```

3. **Wait for services to be ready** (about 30-60 seconds)
   ```bash
   # Check if services are running
   docker ps
   ```

4. **Pull the Ollama model**
   ```bash
   docker exec shopping-assistant-ollama ollama pull llama3.1:8b
   ```

5. **The backend will automatically reconnect** (it has auto-reload enabled)
   - Or restart it manually:
   ```bash
   cd ai-shopping-assistant
   uvicorn app.main:app --reload
   ```

6. **Refresh the frontend** at http://localhost:3000

#### Option 2: Install Services Locally (Advanced)

If you can't use Docker, install each service separately:

**1. Install PostgreSQL 16**
   - Download from: https://www.postgresql.org/download/windows/
   - During installation:
     - Set password to: `postgres`
     - Port: `5432`
   - Create database:
     ```sql
     CREATE DATABASE shopping_assistant;
     ```

**2. Install Redis 7**
   - Download from: https://github.com/microsoftarchive/redis/releases
   - Or use WSL: `wsl sudo apt install redis-server`
   - Start Redis on port 6379

**3. Install MongoDB 7**
   - Download from: https://www.mongodb.com/try/download/community
   - Install as a service
   - Default port: 27017

**4. Install Ollama**
   - Download from: https://ollama.ai/download
   - Install and start Ollama
   - Pull model: `ollama pull llama3.1:8b`
   - Default port: 11434

**5. Verify all services are running**
   ```powershell
   # Check PostgreSQL
   psql -U postgres -d shopping_assistant
   
   # Check Redis
   redis-cli ping
   
   # Check MongoDB
   mongosh
   
   # Check Ollama
   curl http://localhost:11434/api/tags
   ```

**6. Restart the backend**
   ```bash
   cd ai-shopping-assistant
   uvicorn app.main:app --reload
   ```

#### Option 3: Run in Demo Mode (Limited Functionality)

If you just want to see the UI without backend functionality:

1. **Stop the backend** (it's failing anyway)
   ```powershell
   Stop-Process -Name "python" -Force
   ```

2. **Keep only the frontend running**
   - Frontend will still load at http://localhost:3000
   - You can see the UI design and components
   - Login and data features won't work

3. **Explore the code instead**
   - Review the React components in `frontend/src/components/`
   - Check API endpoints in `app/api/routes/`
   - Read the documentation files

---

## 🔍 Checking Service Status

### Check if Docker is running
```powershell
docker --version
docker ps
```

### Check if PostgreSQL is running
```powershell
# Via Docker
docker ps | Select-String postgres

# Via local installation
Get-Service | Select-String postgres
```

### Check if Redis is running
```powershell
# Via Docker
docker ps | Select-String redis

# Via local installation
redis-cli ping
```

### Check if MongoDB is running
```powershell
# Via Docker
docker ps | Select-String mongo

# Via local installation
Get-Service | Select-String mongodb
```

### Check if Ollama is running
```powershell
# Via Docker
docker ps | Select-String ollama

# Via local installation
curl http://localhost:11434/api/tags
```

---

## 🐛 Common Issues

### Issue: Docker not installed
**Error:** `docker: command not found`

**Solution:** Install Docker Desktop from https://www.docker.com/products/docker-desktop

### Issue: Docker not running
**Error:** `Cannot connect to the Docker daemon`

**Solution:** Start Docker Desktop application

### Issue: Port already in use
**Error:** `Port 5432 is already allocated`

**Solution:** 
```powershell
# Find what's using the port
Get-NetTCPConnection -LocalPort 5432 | Select-Object OwningProcess

# Stop the process
Stop-Process -Id <PID> -Force
```

### Issue: Ollama model not found
**Error:** `Model llama3.1:8b not found`

**Solution:**
```bash
docker exec shopping-assistant-ollama ollama pull llama3.1:8b
```

### Issue: Backend still failing after starting Docker
**Solution:** 
1. Wait 30-60 seconds for services to fully start
2. Check service health:
   ```bash
   docker ps
   docker logs shopping-assistant-postgres
   ```
3. Restart backend:
   ```bash
   cd ai-shopping-assistant
   uvicorn app.main:app --reload
   ```

---

## 📊 Service Dependencies

The application requires these services in this order:

```
1. PostgreSQL (Port 5432) - Database
   ↓
2. Redis (Port 6379) - Cache
   ↓
3. MongoDB (Port 27017) - Document store
   ↓
4. Ollama (Port 11434) - LLM service
   ↓
5. Backend (Port 8000) - FastAPI
   ↓
6. Frontend (Port 3000) - React
```

If any service in the chain is missing, the backend will fail to start.

---

## 🚀 Quick Fix (Docker)

The fastest way to fix the "Failed to fetch" error:

```bash
# 1. Install Docker Desktop (if not installed)
# Download from: https://www.docker.com/products/docker-desktop

# 2. Start Docker Desktop

# 3. Run this command
docker compose -f ai-shopping-assistant/docker-compose.yml up -d

# 4. Wait 60 seconds

# 5. Pull Ollama model
docker exec shopping-assistant-ollama ollama pull llama3.1:8b

# 6. Refresh http://localhost:3000
```

---

## 📞 Still Having Issues?

1. **Check backend logs** (Terminal ID 5)
   - Look for specific error messages
   - Check which service is failing to connect

2. **Check Docker logs**
   ```bash
   docker logs shopping-assistant-postgres
   docker logs shopping-assistant-redis
   docker logs shopping-assistant-mongo
   docker logs shopping-assistant-ollama
   ```

3. **Verify environment variables**
   - Check `.env` file
   - Ensure connection strings match your setup

4. **Review documentation**
   - See `EXECUTION_GUIDE.md` for detailed setup
   - See `PROJECT_STATUS.md` for current limitations

---

## ✅ Success Indicators

You'll know everything is working when:

1. **Backend logs show:**
   ```
   INFO: Application startup complete.
   INFO: Uvicorn running on http://0.0.0.0:8000
   ```

2. **Frontend loads without errors**
   - No "Failed to fetch" message
   - Login form is functional

3. **API docs are accessible**
   - http://localhost:8000/docs loads successfully

4. **Health check passes**
   - http://localhost:8000/health returns 200 OK

---

## 🎯 Recommended Path

For the best experience:

1. ✅ Install Docker Desktop
2. ✅ Start all services with docker-compose
3. ✅ Pull Ollama model
4. ✅ Refresh the application
5. ✅ Login with demo@shop.com / Demo@123
6. ✅ Enjoy the full AI shopping experience!

---

**Need more help? Check the other documentation files or review the error logs for specific issues.**
