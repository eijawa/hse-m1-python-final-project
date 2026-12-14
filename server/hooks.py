import structlog

from server.logging import setup_logging

logger = structlog.get_logger("gunicorn.hooks")


def on_post_worker_init(worker) -> None:
    setup_logging()
    logger.info("Worker post-init. Logging set up successfully", worker_pid=worker.pid)
