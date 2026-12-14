import os
from logging.config import dictConfig
from pathlib import Path

import structlog

from server.core.settings import settings

_SHARED = [
    structlog.contextvars.merge_contextvars,
    structlog.stdlib.add_logger_name,
    structlog.stdlib.add_log_level,
    structlog.stdlib.PositionalArgumentsFormatter(),
    structlog.processors.TimeStamper(fmt="iso", utc=True),
    structlog.processors.StackInfoRenderer(),
    structlog.processors.format_exc_info,
    structlog.processors.UnicodeDecoder(),
    structlog.processors.CallsiteParameterAdder(
        {
            structlog.processors.CallsiteParameter.FILENAME,
            structlog.processors.CallsiteParameter.FUNC_NAME,
            structlog.processors.CallsiteParameter.LINENO,
        }
    ),
]


def _gen_timed_rotating_handler(name: str, *, dirpath: Path | str) -> dict:
    dirpath = Path(dirpath)
    if not dirpath.exists():
        dirpath.mkdir(parents=True, exist_ok=True)

    return {
        "class": "logging.handlers.TimedRotatingFileHandler",
        "filename": f"{dirpath}/{name}_{os.getpid()}.log",
        "when": "midnight",
        "interval": 1,
        "backupCount": 3,
        "utc": True,
        "encoding": "UTF-8",
        "formatter": "json",
    }


_SERVER_LOGGERS = ("uvicorn", "uvicorn.error", "gunicorn", "gunicorn.error")
_LIB_LOGGERS = list()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": structlog.stdlib.ProcessorFormatter,
            "foreign_pre_chain": _SHARED,  # для логов не из structlog (uvicorn и т.п.)
            "processors": [
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.dict_tracebacks,
                structlog.processors.JSONRenderer(),
            ],
        },
        "console": {
            "()": structlog.stdlib.ProcessorFormatter,
            "foreign_pre_chain": _SHARED,
            "processors": [
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.dev.ConsoleRenderer(),
            ],
        },
    },
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "console",
        },
        "std_error": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "console",
            "level": "ERROR",
        },
        "null": {"class": "logging.NullHandler"},
        **{
            n: _gen_timed_rotating_handler(
                n, dirpath=settings.monitoring.logging.dirpath
            )
            for n in _LIB_LOGGERS
        },
    },
    "root": {"handlers": ["stdout"], "level": "INFO"},
    "loggers": {
        **{n: {"handlers": [], "propagate": True} for n in _SERVER_LOGGERS},
        **{
            n: {"handlers": [n, "std_error"], "propagate": False, "level": "INFO"}
            for n in _LIB_LOGGERS
        },
    },
}


structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        *_SHARED,
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)


def setup_logging():
    dictConfig(LOGGING)
