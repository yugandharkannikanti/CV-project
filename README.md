# CV Inference Dashboard

A full-stack web application for running computer vision inference on images and videos.
Upload a file, pick a model, and the system processes it asynchronously in the background.
Results are shown in an interactive dashboard where the metadata sidebar syncs with video playback frame by frame.

---

## Table of Contents

1. [What It Does](#what-it-does)
2. [Architecture](#architecture)
3. [Prerequisites](#prerequisites)
4. [Quick Start](#quick-start)
5. [Configuration](#configuration)
6. [API Reference](#api-reference)
7. [Project Structure](#project-structure)
8. [Running Tests](#running-tests)
9. [Known Limitations & Future Work](#known-limitations--future-work)

---

## What It Does

- **Upload** an image (JPG, PNG) or video (MP4, AVI, MOV) through a drag-and-drop UI.
- **Choose a model**: YOLOv8 detection (bounding boxes) or YOLOv8-Seg (segmentation masks).
- The backend queues the job and a Celery worker runs YOLO inference asynchronously.
- The frontend polls the job status every 2 seconds until processing completes.
- **View results** on the dashboard: annotated image or video player with a live metadata sidebar showing detected objects, confidence scores, and inference time per frame.
- **Jobs history** page lists all past jobs with status, model, filename, and a link to each dashboard.

---

## Architecture

```
Browser (http://localhost:5173)
        │
        │  HTTP (Axios / SWR polling)
        ▼
┌───────────────────┐
│   Frontend        │  React 19 + Vite + Tailwind CSS
│   :5173           │
└────────┬──────────┘
         │  REST API calls
         ▼
┌───────────────────┐      Celery task queue      ┌────────────────────┐
│   Backend API     │ ──────────────────────────▶ │   Celery Worker    │
│   FastAPI :8000   │                             │   (YOLO inference) │
└────────┬──────────┘                             └─────────┬──────────┘
         │                                                  │
         └──────────────────┬───────────────────────────────┘
                            │
                   ┌────────▼────────┐
                   │   Redis :6379   │
                   │ (broker+backend)│
                   └─────────────────┘

Storage (mounted volume: ./backend:/app inside containers)
  /app/data/uploads/        ← uploaded files
  /app/data/results/
    predictions/            ← annotated images
    videos/                 ← annotated videos
    metadata/               ← per-frame JSON
  /app/jobs.db              ← SQLite job records
```

**Request flow:**
1. Browser uploads file → `POST /upload` → file saved, job row created in SQLite (status: `queued`), Celery task dispatched.
2. Celery worker picks up task → loads YOLO model → runs inference → saves annotated output + JSON metadata → updates job status to `completed`.
3. Frontend polls `GET /jobs/{id}` every 2 s. When status is `completed`, it renders the result.

---

## Prerequisites

You only need **Docker Desktop**. Nothing else (no Python, no Node.js, no Redis) needs to be installed on your machine.

### Install Docker Desktop

| OS | Download |
|---|---|
| Windows | https://docs.docker.com/desktop/install/windows-install/ |
| macOS | https://docs.docker.com/desktop/install/mac-install/ |
| Linux | https://docs.docker.com/desktop/install/linux-install/ |

**Windows users — important:**
After installing, open Docker Desktop and confirm it is running **Linux containers** (not Windows containers).
Right-click the Docker icon in the system tray. If the menu shows *"Switch to Linux containers…"*, click it.
If it shows *"Switch to Windows containers…"*, you are already in Linux mode — do nothing.

### Verify Docker is working

Open a terminal and run:

```bash
docker --version
# Docker version 24.x.x or higher

docker compose version
# Docker Compose version v2.x.x or higher

docker run --rm hello-world
# Should print "Hello from Docker!" — confirms your engine is working
```

If any of those fail, fix Docker before continuing.

### Disk space

The first build downloads Python deps, Node deps, FFmpeg, and YOLO weights. You need at least **10 GB free** on the drive where Docker stores its images.

To check Docker's disk limit: Docker Desktop → Settings → Resources → Advanced → Disk image size. Set it to at least **60 GB**.

---

## Quick Start

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd CV_project

# 2. Copy the environment file (default values work out of the box)
cp .env.example .env        # macOS / Linux
copy .env.example .env      # Windows Command Prompt
Copy-Item .env.example .env # Windows PowerShell

# 3. Start everything with one command
docker compose up --build
```

The first build takes **5–10 minutes** because it downloads base images and installs all dependencies. Subsequent starts (without `--build`) take under 30 seconds.

**You are ready when you see these lines in the logs:**

```
cv-redis    | Ready to accept connections
cv-backend  | Application startup complete.
cv-worker   | celery@<host> ready.
cv-frontend | ➜  Local:   http://localhost:5173/
```

**Open the app:**

| URL | What it is |
|---|---|
| http://localhost:5173 | Frontend (upload + dashboard) |
| http://localhost:8000/docs | Interactive API docs (Swagger UI) |
| http://localhost:8000/health | Backend health check |

---

## Configuration

All configuration is done through environment variables. Copy `.env.example` to `.env` — the defaults work for Docker Compose without any changes.

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `CV Full Stack Backend` | Title shown in API docs |
| `API_V1_PREFIX` | `/api/v1` | API version prefix (not currently used in routes) |
| `DATABASE_URL` | `sqlite:///./jobs.db` | SQLite DB path, relative to `/app` inside the container |
| `REDIS_URL` | `redis://redis:6379/0` | Redis URL — `redis` is the Docker service name, not localhost |
| `MAX_FILE_SIZE_MB` | `500` | Maximum upload file size in megabytes |
| `ALLOWED_EXTENSIONS` | `jpg,jpeg,png,mp4,avi,mov` | Comma-separated list of accepted file extensions |
| `DEFAULT_MODEL` | `yolov8n` | Internal model name used when none is specified |
| `UPLOAD_DIR` | `data/uploads` | Where uploaded files are saved (relative to `/app`) |
| `RESULT_DIR` | `data/results` | Where processed outputs are saved (relative to `/app`) |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend URL the browser uses to make API calls |

> **Note:** `REDIS_URL` must use `redis://redis:6379/0` (service name `redis`) inside Docker, not `localhost`. If you run the backend outside Docker, change it to `redis://localhost:6379/0`.

---

## API Reference

The backend runs at `http://localhost:8000`. Interactive Swagger UI is at `http://localhost:8000/docs`.

### POST /upload

Upload a file and create an inference job. Returns immediately with a `job_id` — processing happens asynchronously.

**Request** — multipart form-data:

| Field | Type | Required | Values |
|---|---|---|---|
| `file` | file | yes | JPG, PNG, MP4, AVI, MOV |
| `model_name` | string | yes | `detection` or `segmentation` |

**Response** `200 OK`:
```json
{
  "job_id": 1,
  "filename": "a1b2c3d4-uuid.jpg",
  "status": "queued",
  "model_name": "yolov8n"
}
```

**Example:**
```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@/path/to/photo.jpg" \
  -F "model_name=detection"
```

**Error responses:**
- `400` — invalid model name or unsupported file extension
- `400` — file exceeds `MAX_FILE_SIZE_MB`

---

### GET /jobs

List all jobs, newest first.

**Response** `200 OK`:
```json
[
  {
    "id": 3,
    "filename": "uuid3.jpg",
    "status": "completed",
    "model_name": "yolov8n"
  },
  {
    "id": 2,
    "filename": "uuid2.mp4",
    "status": "processing",
    "model_name": "yolov8n-seg"
  }
]
```

**Example:**
```bash
curl http://localhost:8000/jobs
```

---

### GET /jobs/{job_id}

Get status and details of a specific job. Poll this endpoint to check if processing is complete.

**Response** `200 OK`:
```json
{
  "id": 1,
  "filename": "a1b2c3d4-uuid.jpg",
  "status": "completed",
  "model_name": "yolov8n"
}
```

**Status values:**
| Status | Meaning |
|---|---|
| `queued` | Job created, waiting for a worker to pick it up |
| `processing` | Worker is currently running inference |
| `completed` | Inference finished, result is available |
| `failed` | An error occurred — check worker logs |

**Example:**
```bash
curl http://localhost:8000/jobs/1
```

---

### GET /jobs/{job_id}/result

Download the annotated output file (image or video). Returns the file as a binary download.

**Example — save to disk:**
```bash
# Image
curl -OJ http://localhost:8000/jobs/1/result

# Video
curl -OJ http://localhost:8000/jobs/2/video
```

> For images, use `/result`. For videos, use `/video`.

---

### GET /jobs/{job_id}/metadata

Fetch all frame metadata as a JSON object. For images this is a flat detection list; for videos it is a per-frame array.

**Image metadata response:**
```json
{
  "filename": "a1b2c3d4-uuid.jpg",
  "model": "yolov8n",
  "detections": [
    {
      "class_id": 0,
      "class_name": "person",
      "confidence": 0.91,
      "bbox": { "x1": 120, "y1": 80, "x2": 340, "y2": 460 }
    }
  ]
}
```

**Video metadata response:**
```json
{
  "filename": "uuid.mp4",
  "fps": 30,
  "width": 1280,
  "height": 720,
  "total_frames": 450,
  "frames": [
    {
      "frame_index": 0,
      "timestamp": 0.0,
      "detections": [
        {
          "class_id": 2,
          "class_name": "car",
          "confidence": 0.87,
          "bbox": { "x1": 50, "y1": 200, "x2": 400, "y2": 500 }
        }
      ],
      "detection_count": 1
    }
  ]
}
```

**Example:**
```bash
curl http://localhost:8000/jobs/1/metadata
```

---

### GET /dashboard/stats

Returns a count of jobs grouped by status.

**Response** `200 OK`:
```json
{
  "total_jobs": 10,
  "completed": 7,
  "processing": 1,
  "queued": 2,
  "failed": 0
}
```

**Example:**
```bash
curl http://localhost:8000/dashboard/stats
```

---

### GET /health

Simple liveness check.

**Response** `200 OK`:
```json
{ "status": "healthy" }
```

---

## Project Structure

```
CV_project/
├── backend/                    Python backend
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── celery_app.py           Celery app instance + broker config
│   ├── yolov8n.pt              YOLOv8 Nano detection weights (6.5 MB)
│   ├── yolov8n-seg.pt          YOLOv8 Nano segmentation weights (7 MB)
│   ├── jobs.db                 SQLite database (auto-created on first run)
│   ├── data/
│   │   ├── uploads/            Raw uploaded files
│   │   └── results/
│   │       ├── predictions/    Annotated images
│   │       ├── videos/         Annotated videos
│   │       └── metadata/       Per-frame JSON files
│   └── app/
│       ├── main.py             FastAPI app, middleware, router registration
│       ├── api/routes/
│       │   ├── upload_routes.py
│       │   ├── job_routes.py
│       │   ├── inference_routes.py
│       │   ├── metadata_routes.py
│       │   └── dashboard_routes.py
│       ├── core/
│       │   ├── config.py       Pydantic settings (reads from .env)
│       │   ├── constants.py    AVAILABLE_MODELS dict
│       │   ├── job_status.py   JobStatus enum
│       │   └── model_loader.py Loads YOLO models at startup
│       ├── db/
│       │   ├── database.py     SQLAlchemy engine + SessionLocal
│       │   ├── models.py       Job ORM model
│       │   └── repository.py  JobRepository (create, get, list, update)
│       ├── schemas/
│       │   ├── job.py          JobCreate, JobResponse, JobStatusUpdate
│       │   └── upload.py       UploadRequest, UploadResponse
│       ├── services/
│       │   ├── file_service.py         Save uploads with UUID filename
│       │   ├── inference_service.py    Image inference logic
│       │   └── video_inference_service.py  Video inference + FFmpeg encode
│       └── tasks/
│           ├── image_tasks.py  Celery task: process_image(job_id)
│           └── video_tasks.py  Celery task: process_video(job_id)
│
├── frontend/                   React frontend
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── package.json
│   └── src/
│       ├── main.jsx            React entry point
│       ├── App.jsx             Router (/, /jobs, /dashboard/:jobId)
│       ├── pages/
│       │   ├── UploadPage.jsx
│       │   ├── JobsPage.jsx
│       │   └── DashboardPage.jsx
│       ├── components/         15 reusable components
│       ├── hooks/
│       │   ├── useJobPolling.js    SWR polling until job completes
│       │   └── useFrameSync.js     Syncs video time → metadata frame
│       └── utils/
│           ├── formatters.js
│           └── frameUtils.js
│
├── docker-compose.yml
├── .env.example
├── .dockerignore
├── README.md
└── docs/
    ├── setup.md
    └── testing.md
```

---

## Running Tests

```bash
# Run backend tests inside the running container
docker compose exec backend pytest -v

# Run with coverage report
docker compose exec backend pytest -v --tb=short

# If containers are not running, start just the backend first
docker compose up -d backend
docker compose exec backend pytest -v
```

Test files are in `backend/app/` — files prefixed with `test_`.

---

## Known Limitations & Future Work

| Area | Current State | Improvement |
|---|---|---|
| **GPU** | CPU-only. Large videos (>5 min) can take several minutes. | Add `nvidia-docker` runtime and CUDA base image |
| **Database** | SQLite — single file, no concurrent writes | Swap to PostgreSQL for multi-worker or production use |
| **Auth** | None — all jobs are visible to everyone | Add JWT authentication |
| **Streaming** | Video is fully processed before results appear | Add WebSocket endpoint to stream frames as they're processed |
| **Model variety** | Only YOLOv8n (nano) models bundled | Swap `.pt` files in `backend/` and update `model_loader.py` |
| **File cleanup** | Uploads and results accumulate indefinitely | Add a scheduled cleanup job or retention policy |
