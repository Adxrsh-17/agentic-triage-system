# ADR 0001: Selection of ARQ over Celery for Asynchronous Job Orchestration

## Status
Accepted

## Context
TriageFlow processes clinical intake assessments asynchronously to prevent HTTP connection timeouts and provide real-time node-by-node execution feedback to clinicians. The FastAPI backend is completely asynchronous (`async`/`await` natively based on `asyncio`).

We evaluated two primary task queue backends:
1. **Celery**: The standard Python distributed task queue.
2. **ARQ**: An `asyncio`-native job queue powered by Redis and `asyncio.Task`.

## Decision
We chose **ARQ** as the asynchronous job engine for TriageFlow.

## Rationale
1. **Asyncio Native Integration**: FastAPI and our data access layer (`asyncpg`, `httpx`, `redis-py`) are non-blocking async. Celery is historically synchronous and threaded; running async coroutines in Celery requires awkward event-loop bridging or `asgiref.sync_to_async` wrappers, increasing event loop contention and latency.
2. **Lightweight Footprint & Zero Bloat**: Celery pulls in heavyweight dependencies including `kombu`, `billiard`, `amqp`, and `vine`. ARQ has minimal dependencies and runs directly against Redis with minimal memory overhead.
3. **Native Redis Pub/Sub Synergy**: ARQ integrates seamlessly with Redis async connection pools. The worker can execute the triage pipeline and simultaneously publish fine-grained node progress events (`intake`, `risk`, `safety`, `sbar`) directly into Redis Pub/Sub channels for Server-Sent Events (SSE) streaming.
4. **Developer Experience & Maintainability**: ARQ worker definitions are concise, type-annotated Python async functions, simplifying unit testing and containerized execution in Docker Compose.

## Consequences
- Requires Redis 6.0+ as the message broker.
- Tasks must be async Python functions.
- If distributed multi-broker workflows (e.g. RabbitMQ + SQS hybrid) are required in future enterprise deployments, an adapter layer or migration path may be introduced.
