# Test Plan

This document covers both manual UI tests and API-level tests using `curl`. Run them in order after a clean `docker compose up --build`.

---

## Prerequisites

1. All four services are running:
   ```bash
   docker compose up --build
   ```
2. All containers show `Up` in:
   ```bash
   docker compose ps
   ```
3. Backend health check passes:
   ```bash
   curl http://localhost:8000/health
   # Expected: {"status":"healthy"}
   ```
4. Browser open at http://localhost:5173

**Test files you need:**
- A `.jpg` or `.png` image (any photo from your phone/computer works)
- An `.mp4` video (any short clip — 10–30 seconds is ideal for speed)
- A file with an unsupported extension (e.g. rename any file to `.pdf` or `.txt`)

---

## Manual Test Cases

---

### TC-01 — Upload a JPEG image (Detection)

**Goal:** Verify the full image inference pipeline end to end.

**Steps:**
1. Go to http://localhost:5173
2. Drag a `.jpg` or `.jpeg` file onto the grey drop zone, or click it to open a file picker
3. The model selector appears — click the **Detection (YOLOv8)** card
4. Click the **Upload** button
5. Watch the status indicator on screen

**Expected result:**
- Upload progress bar fills to 100%
- Status badge changes: `queued` → `processing` → `completed`
- Page automatically navigates to the dashboard
- The annotated image is displayed with bounding boxes drawn around detected objects
- The metadata sidebar shows the list of detected objects with class names and confidence scores (e.g. `person 0.91`, `car 0.87`)

**If it fails:**
- Check `docker compose logs worker` — the inference error will appear there
- Make sure the uploaded file is a valid image (not corrupted)

---

### TC-02 — Upload a JPEG image (Segmentation)

**Goal:** Verify the segmentation model produces different annotations than detection.

**Steps:**
1. Go to http://localhost:5173
2. Upload the **same image** used in TC-01
3. Select the **Segmentation (YOLOv8-Seg)** card this time
4. Click Upload and wait for completion

**Expected result:**
- Annotated image shows **segmentation masks** (coloured filled regions) instead of plain bounding boxes
- The metadata sidebar shows the same detected objects but with `mask_present: true`
- Both this job and the TC-01 job are visible in the Jobs History page with different `model_name` values

---

### TC-03 — Upload an MP4 video

**Goal:** Verify the video inference pipeline, FFmpeg re-encoding, and per-frame metadata.

**Steps:**
1. Go to http://localhost:5173
2. Drag an `.mp4` file onto the drop zone
3. Select any model
4. Click Upload

**Expected result:**
- Status cycles through `queued` → `processing` → `completed` (video takes longer than images — allow 1–5 minutes depending on length)
- On the dashboard, the annotated video plays in the HTML5 video player
- The video has bounding boxes or masks drawn on each frame
- The metadata sidebar shows detections for the **current frame** as the video plays

**Note:** If the video is long (>2 minutes), processing will take a while. Use a short clip (10–30 seconds) for testing.

---

### TC-04 — Metadata sidebar syncs with video playback

**Goal:** Verify the sidebar updates in real time as the video plays.

**Prerequisites:** TC-03 must be completed (a processed video job exists).

**Steps:**
1. Open the dashboard for the processed video job
2. Click Play
3. Watch the metadata sidebar while the video plays — detections should change as different frames appear
4. Click Pause
5. Drag the seekbar to a different position (e.g. scrub to roughly halfway through)
6. The sidebar should immediately update to show detections for that frame

**Expected result:**
- The sidebar updates continuously during playback — detected objects match what is visible on screen at that moment
- Scrubbing the seekbar instantly updates the sidebar without any delay
- The frame counter / timestamp display matches the current position

---

### TC-05 — Model switching (same file, both models)

**Goal:** Verify both models work and both results appear in Jobs History.

**Steps:**
1. Upload the same image file twice:
   - First upload: select **Detection**
   - Second upload: select **Segmentation**
2. Navigate to http://localhost:5173/jobs

**Expected result:**
- Both jobs appear in the Jobs History table
- They have the same filename (or similar UUID-based name) but different `model_name` values (`yolov8n` and `yolov8n-seg`)
- Clicking each job's link opens its own dashboard with the correct annotation style

---

### TC-06 — Error handling: unsupported file type

**Goal:** Verify the backend rejects invalid file types gracefully.

**Steps:**
1. Go to http://localhost:5173
2. Try to upload a `.pdf`, `.gif`, `.txt`, or `.docx` file

**Expected result:**
- A friendly error message is shown in the UI (e.g. "Unsupported file type" or "Invalid file extension")
- No job is created — the Jobs History page shows the same number of jobs as before
- The backend returns HTTP 400

**Verify via API:**
```bash
# Create a test file
echo "test" > test.pdf

curl -X POST http://localhost:8000/upload \
  -F "file=@test.pdf" \
  -F "model_name=detection"

# Expected response:
# HTTP 400
# {"detail": "Unsupported file type"}
```

---

### TC-07 — Jobs history page

**Goal:** Verify the jobs list shows all submitted jobs with correct information.

**Steps:**
1. Submit at least 3 different jobs (mix of images and videos, different models)
2. Navigate to http://localhost:5173/jobs

**Expected result:**
- All submitted jobs appear in the table
- Each row shows: job ID, filename, status badge, model name
- Status badges use correct colours (e.g. green for `completed`, yellow for `processing`)
- Each row has a clickable link that opens the correct dashboard

---

### TC-08 — Large file handling

**Goal:** Verify a large video processes without crashing.

**Steps:**
1. Upload a video file that is at least 100 MB
2. Wait for the job to complete (may take several minutes)

**Expected result:**
- The job does not get stuck in `processing` indefinitely
- The status eventually reaches `completed`
- The annotated video is playable in the dashboard

**Note:** If the job transitions to `failed`, check worker logs:
```bash
docker compose logs worker --tail=100
```

---

### TC-09 — Backend API (curl-based)

**Goal:** Verify all API endpoints return correct responses without using the UI.

Run these commands in a terminal while the app is running:

**Health check:**
```bash
curl http://localhost:8000/health
# Expected: {"status":"healthy"}
```

**Upload an image:**
```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@photo.jpg" \
  -F "model_name=detection"
# Expected:
# {
#   "job_id": 1,
#   "filename": "some-uuid.jpg",
#   "status": "queued",
#   "model_name": "yolov8n"
# }
```

**Poll job status (replace 1 with your job_id):**
```bash
curl http://localhost:8000/jobs/1
# Expected:
# {
#   "id": 1,
#   "filename": "some-uuid.jpg",
#   "status": "completed",
#   "model_name": "yolov8n"
# }
```

**List all jobs:**
```bash
curl http://localhost:8000/jobs
# Expected: JSON array of job objects, newest first
```

**Get metadata (after job is completed):**
```bash
curl http://localhost:8000/jobs/1/metadata
# Expected: JSON with detections array
```

**Get dashboard stats:**
```bash
curl http://localhost:8000/dashboard/stats
# Expected:
# {
#   "total_jobs": 1,
#   "completed": 1,
#   "processing": 0,
#   "queued": 0,
#   "failed": 0
# }
```

**Invalid model name (should return 400):**
```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@photo.jpg" \
  -F "model_name=invalid_model"
# Expected: HTTP 400 {"detail":"Invalid model selection"}
```

**Non-existent job (should return 404):**
```bash
curl http://localhost:8000/jobs/99999
# Expected: HTTP 404 {"detail":"Job not found"}
```

---

## Automated Tests

```bash
# Run all backend tests (containers must be running)
docker compose exec backend pytest -v

# Run with short traceback on failure
docker compose exec backend pytest -v --tb=short

# Run a specific test file
docker compose exec backend pytest app/tests/test_upload.py -v

# Run without container (if you have a local virtualenv)
cd backend
pip install -r requirements.txt
pytest -v
```

Test files are located in `backend/app/tests/` (or any file matching `test_*.py` within `backend/app/`).

---

## Checking Logs When a Test Fails

```bash
# All service logs (last 50 lines each)
docker compose logs --tail=50

# Worker logs only (where inference errors appear)
docker compose logs worker --tail=100

# Backend logs only (where API errors appear)
docker compose logs backend --tail=100

# Live log stream (Ctrl+C to stop)
docker compose logs -f worker
```
