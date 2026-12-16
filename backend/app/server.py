"""Yerel sunucuyu başlatır: `python -m app.server`."""

import logging
import os
import signal
import threading
import time

import uvicorn

from app.main import create_app

HOST = "127.0.0.1"
# Masaüstü tarafındaki BACKEND_PORT ile aynı olmalı (desktop/src/shared/constants.ts).
PORT = 47615
PARENT_PID_ENV = "COPILOT_PARENT_PID"
PARENT_POLL_SECONDS = 1.0

logger = logging.getLogger(__name__)


def is_process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _exit_when_parent_dies(parent_pid: int) -> None:
    while is_process_alive(parent_pid):
        time.sleep(PARENT_POLL_SECONDS)
    logger.info("Masaüstü uygulaması kapandı, backend de kapanıyor")
    os.kill(os.getpid(), signal.SIGTERM)


def watch_parent() -> None:
    """Masaüstü uygulaması nasıl kapanırsa kapansın backend arkada kalmasın."""
    raw = os.environ.get(PARENT_PID_ENV, "")
    if not raw.isdigit():
        return
    threading.Thread(target=_exit_when_parent_dies, args=(int(raw),), daemon=True).start()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    watch_parent()
    uvicorn.run(create_app(), host=HOST, port=PORT)


if __name__ == "__main__":
    main()
