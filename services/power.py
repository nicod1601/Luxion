"""Extinction, redémarrage et veille (toujours confirmés avant)."""
import subprocess

FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(*command) -> bool:
    try:
        return subprocess.run(command, capture_output=True, timeout=30,
                              creationflags=FLAGS).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def shutdown(minutes: int = 1, restart: bool = False) -> bool:
    return _run("shutdown", "/r" if restart else "/s", "/t", str(max(1, minutes) * 60))


def cancel() -> bool:
    return _run("shutdown", "/a")


def sleep() -> bool:
    return _run("rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0")
