import os
import sys
import logging
import subprocess

logger = logging.getLogger(__name__)

RESTART_PID_ENV = "SD_RESTART_PARENT_PID"

CREATE_BREAKAWAY_FROM_JOB = 0x01000000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def relaunch_self() -> bool:
    """Start a fresh copy of this app outside the kill-on-close job.
    Returns True if the new process was launched."""
    if sys.platform != "win32":
        return False

    frozen = getattr(sys, "frozen", False)
    args = [sys.executable] + (sys.argv[1:] if frozen else sys.argv)

    env = os.environ.copy()
    env.pop("_MEIPASS2", None)                    # PyInstaller < 6.9 onefile
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"    # PyInstaller >= 6.9 onefile
    env[RESTART_PID_ENV] = str(os.getpid())       # child waits for us

    try:
        subprocess.Popen(
            args,
            env=env,
            cwd=os.path.dirname(sys.executable) if frozen else None,
            close_fds=True,
            creationflags=(CREATE_BREAKAWAY_FROM_JOB
                           | DETACHED_PROCESS
                           | CREATE_NEW_PROCESS_GROUP),
        )
        logger.info("Restart: new instance launched")
        return True
    except OSError as e:
        logger.error(f"Restart: could not launch new instance: {e}")
        return False


def wait_for_previous_instance(timeout: float = 15.0) -> None:
    """Call first thing in main(), before locks, server start or job creation."""
    pid = os.environ.pop(RESTART_PID_ENV, None)
    if not pid:
        return
    try:
        import psutil
        psutil.Process(int(pid)).wait(timeout=timeout)
        # The job kills the old children asynchronously; give them a moment
        # to release ports and file handles.
        import time
        time.sleep(0.5)
    except Exception:
        pass  # process already gone, or timed out