import os
import sys
import logging
import subprocess
import platform
import signal
import threading
import time
from datetime import datetime
from time import sleep

import requests

from sd_core.log import setup_logging
from sd_core.util import get_running_path, start_exe
from sd_core.os_util import is_windows
from sd_core.server_discovery import get_active_server_url
from sd_main.keychain_script import clear_keys
from .sd_desktop.main import run_application
from sd_main.sd_desktop.const import VERSION_DISPLAY
from sd_main.job_guard import kill_children_on_exit
from sd_main.restart import wait_for_previous_instance


logger = logging.getLogger(__name__)


def wait_until_server_is_up(timeout: float = 60.0, poll_interval: float = 0.15) -> bool:
    deadline = time.monotonic() + timeout
    attempt = 0

    with requests.Session() as session:
        session.trust_env = False  # Prevent local HTTP_PROXY from intercepting loopback

        while time.monotonic() < deadline:
            base_url = get_active_server_url()
            if base_url:
                try:
                    # (connect_timeout, read_timeout) — fail fast on closed loopback ports
                    resp = session.get(f"{base_url}/api/0/server_status", timeout=(0.1, 0.3))
                    if resp.status_code == 200:
                        return True
                except requests.RequestException as e:
                    if attempt == 0:
                        logger.debug(f"Initial server status check failed: {e}")

            attempt += 1
            if attempt % 7 == 1:
                logger.info(f"Waiting for sd-server... ({datetime.now()})")

            sleep(poll_interval)

    return False


def main() -> None:
    """
    The main function of the application.
    """
    try:
        if is_windows():
            wait_for_previous_instance()

            setup_logging("sd-main", log_file=True)
            clear_keys()

            kill_children_on_exit()
            # if get_window_version() == 10:
            #     os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = '--disable-gpu --disable-webgl'

            if getattr(sys, 'frozen', False):
                running_path = get_running_path()
                sd_server_exe = os.path.join(running_path, "sd-server.exe")
                start_exe(sd_server_exe)
                logger.info("starting sd-server")

                logger.info(f"running path {running_path}")
                frozen_path = os.path.join(running_path, "PySide6")
                logger.info(f"running path of QtWebEngineProcess {frozen_path}")
                os.environ['QTWEBENGINEPROCESS_PATH'] = os.path.join(frozen_path, "QtWebEngineProcess.exe")    
                os.environ['QTWEBENGINE_RESOURCES_PATH'] = os.path.join(frozen_path, "resources")  

            os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = '--disable-gpu --disable-webgl'

            logger.info(f"VERSION => {VERSION_DISPLAY}")
            logger.info(f"env => {os.environ}")

        if platform.system() == "Darwin":
            subprocess.call("syslog -s 'sd-main started'", shell=True)
        
        logger.info("Started sd-main...")

        if platform.system() == "Darwin":
            subprocess.call("syslog -s 'sd-main successfully started logging'", shell=True)

        if sys.platform != "win32":
            try:
                os.setpgrp()
            except PermissionError:
                logger.warning("Permission denied when trying to set process group")
        

        if wait_until_server_is_up():
            run_application()
            logger.info("Application closed, exiting main.")
            sys.exit(0)
        else:
            logger.info("server not running..... ")
            sys.exit(1)

        if sys.platform == "win32":
            try:
                sleep(threading.TIMEOUT_MAX)
            except KeyboardInterrupt:
                logger.info("Keyboard interrupt received, stopping...")
        else:
            def handle_signal(signum, frame):
                logger.info(f"Signal {signum} received, stopping...")
                manager.stop_all()
                sys.exit(0)

            signal.signal(signal.SIGTERM, handle_signal)
            signal.signal(signal.SIGINT, handle_signal)
            signal.pause()

    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
