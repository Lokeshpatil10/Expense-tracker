from celery import Celery

from app.core import config

celery_app = Celery(
    "expenseflow",
    broker=config.get_celery_broker_url(),
    backend=config.get_celery_result_backend(),
    include=["app.background.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    task_default_queue="expenseflow",
    beat_schedule={
        "dispatch-outbox-events": {
            "task": "app.background.tasks.dispatch_outbox_events",
            "schedule": 5.0,
        },
    },
)
