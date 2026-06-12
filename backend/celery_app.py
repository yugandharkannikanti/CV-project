import os

from celery import Celery


redis_url = os.getenv(
    "REDIS_URL",
    "redis://localhost:6379/0"
)

celery = Celery(
    "cv_dashboard",
    broker=redis_url,
    backend=redis_url,
    include=[
        "app.tasks.image_tasks",
        "app.tasks.video_tasks"
    ]
)

celery.conf.update(
    task_track_started=True
)
