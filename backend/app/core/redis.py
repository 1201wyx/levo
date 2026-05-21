import redis
import json
from app.core.config import settings

redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    password=settings.REDIS_PASSWORD,
    decode_responses=True
)

QUEUE_NAME = "music_gen_tasks"

def enqueue_task(task_type: str, payload: dict):
    """
    Enqueues a task to the Redis queue.
    task_type: 'generate', 'analyze'
    payload: dict with necessary data
    """
    task_data = {
        "type": task_type,
        "payload": payload
    }
    # Using RPUSH for FIFO queue
    redis_client.rpush(QUEUE_NAME, json.dumps(task_data))
    return payload.get("task_id")

def get_task_status(task_id: str):
    """
    Checks the status of a task in Redis.
    """
    return redis_client.hgetall(f"task:{task_id}")
