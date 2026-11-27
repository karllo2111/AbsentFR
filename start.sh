#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "============================================================"
echo " 🚀 FaceAttend — Smart Biometric Attendance System          "
echo "    TRASPAC Competition 2027 Edition                       "
echo "============================================================"

# Step 0: Ensure configuration files exist
if [ ! -f backend/.env ]; then
  echo "[Setup] Creating backend/.env from .env.example..."
  cp backend/.env.example backend/.env
fi

# Step 1: Ensure Docker Database is running
echo "[1/4] Checking MariaDB/MySQL database container (Port 3307)..."
if command -v docker &> /dev/null; then
  docker compose up -d
else
  echo "[Warning] Docker is not installed or not in PATH. Assuming local MySQL is already running."
fi

# Step 2: Ensure Backend virtual environment & dependencies
echo "[2/4] Verifying Python backend environment..."
if [ ! -d "backend/.venv" ]; then
  echo "[Setup] Creating Python virtual environment in backend/.venv..."
  python3 -m venv backend/.venv
  echo "[Setup] Installing backend dependencies from requirements.txt..."
  backend/.venv/bin/pip install --upgrade pip
  backend/.venv/bin/pip install -r backend/requirements.txt
fi

# Apply Database Migrations
echo "[3/4] Applying database migrations..."
(cd backend && .venv/bin/alembic upgrade head || true)

# Step 3: Ensure Frontend dependencies
if [ ! -d "frontend/node_modules" ]; then
  echo "[Setup] Installing frontend dependencies (node_modules)..."
  if command -v bun &> /dev/null; then
    (cd frontend && bun install)
  else
    (cd frontend && npm install)
  fi
fi

# Step 4: Launch Services
echo "[4/4] Starting FaceAttend Services:"
echo "------------------------------------------------------------"
echo " 🌐 Frontend Web App : http://localhost:5173"
echo " 🔌 Backend API Docs : http://localhost:8001/docs"
echo " 👤 Admin Credentials: username 'admin' | password 'admin123'"
echo "------------------------------------------------------------"

# Kill any existing process on port 8001 to prevent address collisions
fuser -k 8001/tcp 2>/dev/null || true

# Launch Backend in background
cd backend
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload &
BACKEND_PID=$!
cd ..

trap "echo 'Shutting down FaceAttend...'; kill $BACKEND_PID 2>/dev/null || true; exit 0" EXIT INT TERM

# Launch Frontend
cd frontend
if command -v bun &> /dev/null; then
  bun run dev --host
else
  npm run dev -- --host
fi
