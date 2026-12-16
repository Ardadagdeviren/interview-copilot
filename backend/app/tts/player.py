"""Sesi macOS `afplay` ile çalar.

Ses Electron'dan değil ayrı bir süreçten çıktığı için Copilot'un sistem sesi
kaydına gerçek bir görüşme sesi gibi düşer.
"""

import asyncio
import contextlib
import logging
import os
import shutil
import signal
import tempfile

from app.tts.base import TtsError

logger = logging.getLogger(__name__)

PLAYER_COMMAND = "afplay"
AUDIO_SUFFIX = ".mp3"


class AfplayPlayer:
    def __init__(self, command: str = PLAYER_COMMAND) -> None:
        self._command = command

    async def play(self, audio: bytes) -> None:
        executable = shutil.which(self._command)
        if executable is None:
            raise TtsError(f"Ses çalınamadı: '{self._command}' bulunamadı (yalnızca macOS)")
        path = await asyncio.to_thread(_write_temp, audio)
        try:
            await _run(executable, path)
        finally:
            with contextlib.suppress(OSError):
                os.remove(path)


def _write_temp(audio: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=AUDIO_SUFFIX, delete=False) as file:
        file.write(audio)
        return file.name


async def _run(executable: str, path: str) -> None:
    # Kendi süreç grubunda başlar; iptalde alt süreçleriyle birlikte durdurulur.
    process = await asyncio.create_subprocess_exec(
        executable,
        path,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        returncode = await process.wait()
    except asyncio.CancelledError:
        # Mülakat durduruldu: çalan ses hemen kesilmeli.
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        await process.wait()
        raise
    if returncode != 0:
        logger.error("Ses çalma komutu %s koduyla bitti", returncode)
        raise TtsError("Ses çalınamadı")
