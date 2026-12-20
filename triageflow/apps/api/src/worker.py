"""ARQ Background Worker configuration and async job tasks."""

import logging

import redis.asyncio as aioredis
from arq.connections import RedisSettings
from triage_core import NodeProgressEvent, TriagePipeline, TriageRequest

from apps.api.src.core.config import settings

logger = logging.getLogger("triageflow.arq_worker")


def get_redis_settings() -> RedisSettings:
    """Parse REDIS_URL into ARQ RedisSettings."""
    url = settings.REDIS_URL
    # Default to localhost if url not reachable
    return RedisSettings.from_dsn(url)


async def startup(ctx):
    logger.info("Initializing ARQ Worker for TriageFlow...")
    ctx["pipeline"] = TriagePipeline()
    ctx["redis"] = aioredis.from_url(settings.REDIS_URL)


async def shutdown(ctx):
    logger.info("Shutting down ARQ Worker...")
    if "redis" in ctx:
        await ctx["redis"].close()


async def process_triage_task(ctx, triage_request_dict: dict, job_id: str) -> dict:
    """ARQ job executing triage pipeline and publishing progress events to Redis channel."""
    pipeline: TriagePipeline = ctx.get("pipeline", TriagePipeline())
    redis_client = ctx.get("redis")
    channel_name = f"triage_channel:{job_id}"

    async def on_progress(event: NodeProgressEvent):
        if redis_client:
            await redis_client.publish(channel_name, event.model_dump_json())

    req = TriageRequest.model_validate(triage_request_dict)
    response = await pipeline.execute_async(req, on_progress=on_progress)
    return response.model_dump()


class WorkerSettings:
    functions = [process_triage_task]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = get_redis_settings()
    max_jobs = 10
    job_timeout = 60
