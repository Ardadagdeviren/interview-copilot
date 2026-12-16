import os
import subprocess
import sys

from app.server import is_process_alive


def test_current_process_is_alive():
    assert is_process_alive(os.getpid()) is True


def test_finished_process_is_not_alive():
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()

    assert is_process_alive(process.pid) is False
