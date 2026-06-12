# Setup Guide

This guide takes you from zero to a running application. Follow every step in order.

---

## Step 1 — Install Docker Desktop

Docker Desktop is the only thing you need to install. It bundles Docker Engine, Docker Compose, and a Linux VM. You do not need Python, Node.js, or Redis installed on your machine.

### Windows

1. Download from: https://docs.docker.com/desktop/install/windows-install/
2. Run the installer. When asked, choose **WSL 2** backend (recommended) over Hyper-V.
3. After installation, restart your computer.
4. Open Docker Desktop from the Start menu. Wait for the status bar at the bottom to say **"Engine running"** before proceeding.

**Switch to Linux containers (Windows only):**
Right-click the Docker icon in the system tray (bottom-right taskbar).
- If the menu shows **"Switch to Linux containers…"** — click it.
- If the menu shows **"Switch to Windows containers…"** — you are already in Linux mode. Do nothing.

### macOS

1. Download from: https://docs.docker.com/desktop/install/mac-install/
2. Choose the correct chip variant: **Apple Silicon** (M1/M2/M3) or **Intel**.
3. Drag Docker to Applications. Open it and wait for the status bar to say "Engine running".

### Linux

Follow: https://docs.docker.com/desktop/install/linux-install/

---

## Step 2 — Verify Docker Works

Open a terminal (PowerShell on Windows, Terminal on Mac/Linux) and run:

```bash
docker --version
```
Expected output (version may differ):
```
Docker version 26.x.x, build xxxxxxx
```

```bash
docker compose version
```
Expected output:
```
Docker Compose version v2.x.x
```

```bash
docker run --rm hello-world
```
Expected output includes: `Hello from Docker!`

If any of these fail, fix Docker before continuing. Common fixes:
- Make sure Docker Desktop is fully started (not just launched).
- On Windows, make sure WSL 2 is installed: `wsl --install` in PowerShell (run as Administrator), then restart.

---

## Step 3 — Set Docker Disk Size (first-time only)

The first build downloads ~2 GB of dependencies. If Docker's virtual disk is too small, the build will fail with `Read-only file system` or `input/output error`.

1. Open Docker Desktop.
2. Go to **Settings → Resources → Advanced**.
3. Set **Disk image size** to at least **60 GB**.
4. Click **Apply & Restart**.

---

## Step 4 — Clone the Repository

```bash
git clone <your-repo-url>
cd CV_project
```

---

## Step 5 — Create the Environment File

```bash
# macOS / Linux
cp .env.example .env

# Windows PowerShell
Copy-Item .env.example .env
```

The default values in `.env.example` are already configured for Docker Compose. You do not need to change anything for the app to run locally.

**What the key variables mean:**

| Variable | Value | Why |
|---|---|---|
| `REDIS_URL` | `redis://redis:6379/0` | `redis` is the Docker service name — not `localhost` |
| `DATABASE_URL` | `sqlite:///./jobs.db` | SQLite file at `/app/jobs.db` inside the container |
| `VITE_API_BASE_URL` | `http://localhost:8000` | The browser calls the backend on port 8000 |

---

## Step 6 — Build and Start All Services

```bash
docker compose up --build
```

This single command:
1. Builds the backend image (Python 3.12, installs all pip packages, installs FFmpeg)
2. Builds the frontend image (Node 22, installs all npm packages)
3. Starts Redis, Backend, Celery Worker, and Frontend in dependency order

**First build time:** 5–10 minutes depending on internet speed. This only happens once. Subsequent starts are fast.

**What you will see in the logs:**

```
[+] Building ...
...lots of download/install output...

cv-redis    | 1:M Ready to accept connections tcp
cv-backend  | INFO:     Application startup complete.
cv-worker   | celery@hostname ready.
cv-frontend | ➜  Local:   http://localhost:5173/
```

Do not close this terminal. The logs from all four services stream here.

---

## Step 7 — Verify Every Service is Healthy

Open a **second terminal** and run:

```bash
docker compose ps
```

All four services must show `running` (not `exited`):

```
NAME           IMAGE                    STATUS
cv-redis       redis:7-alpine           Up (healthy)
cv-backend     cv_project-backend       Up (healthy)
cv-worker      cv_project-worker        Up
cv-frontend    cv_project-frontend      Up
```

Check each service individually:

```bash
# Redis — should reply PONG
docker compose exec redis redis-cli ping

# Backend — should return {"status":"healthy"}
curl http://localhost:8000/health

# API docs — should return HTML page
curl -s -o /dev/null -w "HTTP %{http_code}" http://localhost:8000/docs

# Frontend — should return 200
curl -s -o /dev/null -w "HTTP %{http_code}" http://localhost:5173
```

---

## Step 8 — Open the Application

| URL | What it is |
|---|---|
| **http://localhost:5173** | Main app (upload, jobs, dashboard) |
| **http://localhost:8000/docs** | Swagger UI — test all API endpoints interactively |
| **http://localhost:8000/health** | Quick backend health check |

---

## Step 9 — Upload Your First File

1. Go to http://localhost:5173
2. Drag any `.jpg` or `.png` image onto the drop zone (or click to browse).
3. Select **Detection** or **Segmentation** from the model cards.
4. Click **Upload**.
5. The status will show `queued` → `processing` → `completed`.
6. When complete, the annotated image appears with detected objects highlighted.

---

## Model Weights

Both model files are already included in the repository:

| File | Size | Task |
|---|---|---|
| `backend/yolov8n.pt` | 6.5 MB | Object detection (bounding boxes) |
| `backend/yolov8n-seg.pt` | 7.0 MB | Instance segmentation (masks + boxes) |

They are loaded when the backend container starts. No download needed.

**To use a larger/more accurate model:**
1. Download the weights: `python -c "from ultralytics import YOLO; YOLO('yolov8m.pt')"`
2. Copy the `.pt` file into `backend/`.
3. Edit `backend/app/core/model_loader.py` to load the new file.
4. Edit `backend/app/core/constants.py` to add it to `AVAILABLE_MODELS`.
5. Rebuild: `docker compose up --build backend worker`

---

## Stopping the Application

```bash
# Stop all containers (data is preserved)
docker compose down

# Stop and delete all volumes (data is wiped — uploads, results, jobs.db)
docker compose down -v
```

To restart without rebuilding:
```bash
docker compose up
```

---

## Rebuilding After Code Changes

If you edit backend Python code or frontend React code:

```bash
# Rebuild and restart everything
docker compose up --build

# Rebuild only one service (faster)
docker compose up --build backend
docker compose up --build frontend
```

Note: With the volume mount (`./backend:/app`), backend Python changes are picked up automatically by Uvicorn's `--reload` flag — no rebuild needed for backend changes. Frontend changes are also hot-reloaded by Vite.

---

## Troubleshooting

### `exec format error` in Redis logs
**Cause:** Docker pulled a Redis image for the wrong CPU architecture.
**Fix:** Update Docker Desktop to the latest version. The `redis:7-alpine` image should resolve automatically for your architecture.

### `Read-only file system` or `input/output error` during build
**Cause:** Docker Desktop's virtual disk is full.
**Fix:**
1. Clean up: `docker system prune -a --volumes` (type `y` to confirm — this removes unused images/containers)
2. Increase disk size: Docker Desktop → Settings → Resources → Advanced → set to 60 GB+

### Port 8000 already in use
**Cause:** Another process is using port 8000 (maybe a previous uvicorn run).
**Fix (Windows):** `netstat -ano | findstr :8000` to find the PID, then `taskkill /PID <pid> /F`
**Fix (Mac/Linux):** `lsof -ti:8000 | xargs kill`
**Alternative:** Change `"8000:8000"` to `"8001:8000"` in `docker-compose.yml`, then access the backend at port 8001.

### Port 5173 already in use
Same approach as above for port 5173, or change to `"5174:5173"` in `docker-compose.yml`.

### Backend starts but returns 500 errors
**Cause:** Usually a missing or wrong `.env` value.
**Fix:** Check the logs: `docker compose logs backend --tail=50`

### Worker not processing jobs (jobs stay in `queued` forever)
**Cause:** Worker container is not running, or Redis connection failed.
**Fix:**
```bash
docker compose ps          # check worker is Up
docker compose logs worker # look for connection errors
docker compose restart worker
```

### `ModuleNotFoundError` in worker or backend
**Cause:** A Python package is missing (perhaps `requirements.txt` was updated after the image was built).
**Fix:** `docker compose up --build worker backend`

### Video processing never completes
**Cause:** FFmpeg is not available in the backend image, or the video is very large.
**Fix:** Verify FFmpeg: `docker compose exec backend ffmpeg -version`
If the command fails, rebuild: `docker compose up --build backend worker`

### Frontend shows "Network Error" or "Cannot connect to backend"
**Cause:** `VITE_API_BASE_URL` is wrong, or the backend container is not running.
**Fix:**
1. Confirm backend is running: `curl http://localhost:8000/health`
2. Confirm `.env` has `VITE_API_BASE_URL=http://localhost:8000`
3. Restart frontend: `docker compose restart frontend`

### `celery` or `backend` container exits immediately after starting
**Cause:** Redis is not ready yet when the container starts.
**Fix:** The `docker-compose.yml` uses a Redis healthcheck — the backend and worker wait for Redis. If it still fails, run `docker compose up` again (Redis just needs a few seconds on the first start).

---

## Useful Commands Reference

```bash
# View live logs from all services
docker compose logs -f

# View logs from one service only
docker compose logs -f backend
docker compose logs -f worker

# Open a shell inside the backend container
docker compose exec backend bash

# Open a shell inside the frontend container
docker compose exec frontend sh

# Run a one-off Python command in the backend
docker compose exec backend python -c "from app.core.config import settings; print(settings)"

# Check Redis queue depth
docker compose exec redis redis-cli llen celery

# List all jobs in the database
docker compose exec backend python -c "
from app.db.database import SessionLocal
from app.db.models import Job
db = SessionLocal()
for j in db.query(Job).all():
    print(j.id, j.status, j.filename)
"

# Clean up ALL Docker data (images, containers, volumes, cache)
docker system prune -a --volumes
```
