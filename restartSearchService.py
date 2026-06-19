"""
restart_windows_search.py
Stops and restarts the Windows Search service (WSearch) on Windows 11.
Must be run as Administrator.
Log file is written to the same folder as this script.
"""

import subprocess
import sys
import ctypes
import time
import logging
import argparse
from pathlib import Path


# ---------------------------------------------------------------------------
# Logging setup — log file sits next to this script
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
LOG_FILE   = SCRIPT_DIR / "restart_windows_search.log"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),          # also print to console
    ],
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def is_admin():
    """Return True if the process has Administrator privileges."""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_sc(args):
    """Run sc.exe and return (returncode, stdout, stderr)."""
    result = subprocess.run(
        ["sc"] + args,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def get_service_state(service_name):
    """Return the current state string ('RUNNING', 'STOPPED', …) or None."""
    code, out, _ = run_sc(["query", service_name])
    if code != 0:
        return None
    for line in out.splitlines():
        if "STATE" in line:
            parts = line.split(":")
            if len(parts) >= 2:
                return parts[1].strip().split()[-1]
    return None


def wait_for_state(service_name, desired_state, timeout_seconds=30):
    """Poll until the service reaches desired_state or we time out."""
    for _ in range(timeout_seconds):
        if get_service_state(service_name) == desired_state:
            return True
        time.sleep(1)
    return False


# ---------------------------------------------------------------------------
# Main logic
# ---------------------------------------------------------------------------
def restart_windows_search(skip_delay=False):
    SERVICE = "WSearch"

    log.info("=" * 50)
    log.info("  Windows Search Service Restart Utility")
    log.info("=" * 50)
    log.info(f"Log file : {LOG_FILE}")

    # --- Wait 2 minutes after logon ---
    if skip_delay:
        log.info("Skipping 2-minute delay (-now flag detected).")
    else:
        log.info("Waiting 2 minutes before restarting the service...")
        time.sleep(120)
        log.info("2-minute delay completed. Proceeding with service restart.")

    # --- Admin check ---
    if not is_admin():
        log.error("Script must be run as Administrator.")
        log.error("Right-click your terminal and choose 'Run as administrator'.")
        sys.exit(1)

    # --- Current state ---
    state = get_service_state(SERVICE)
    if state is None:
        log.error(f"Could not find the '{SERVICE}' service.")
        log.error("Make sure Windows Search is installed on this system.")
        sys.exit(1)

    log.info(f"Current service state: {state}")

    # --- Stop ---
    if state not in ("STOPPED", "STOP_PENDING"):
        log.info(f"Sending stop command to '{SERVICE}'...")
        code, out, err = run_sc(["stop", SERVICE])
        if code not in (0, 1062):          # 1062 = already stopped
            log.warning(f"sc stop returned code {code}: {err or out}")
        else:
            log.info("Stop command accepted. Waiting for service to stop...")

        if wait_for_state(SERVICE, "STOPPED"):
            log.info("Service stopped successfully.")
        else:
            log.warning("Timed out waiting for service to stop; continuing anyway.")
    else:
        log.info("Service is already stopped; skipping stop step.")

    # --- Start ---
    log.info(f"Sending start command to '{SERVICE}'...")
    code, out, err = run_sc(["start", SERVICE])
    if code != 0:
        log.error(f"sc start returned code {code}: {err or out}")
        log.error("Could not start the Windows Search service.")
        sys.exit(1)

    log.info("Start command accepted. Waiting for service to reach RUNNING state...")
    if wait_for_state(SERVICE, "RUNNING"):
        log.info("Service started successfully.")
        log.info("SUCCESS - Windows Search service has been restarted.")
    else:
        final_state = get_service_state(SERVICE)
        log.warning(f"Timed out. Current state: {final_state}")
        log.warning("Check Event Viewer for more details.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Restart the Windows Search service (WSearch) on Windows 11.",
        epilog=(
            "Examples:\n"
            "  python restartSearchService.py        # Wait 2 minutes, then restart\n"
            "  python restartSearchService.py -now   # Restart immediately\n"
            "  python restartSearchService.py -h     # Show this help message"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-now",
        action="store_true",
        help="Skip the 2-minute delay and restart immediately."
    )
    args = parser.parse_args()
    
    restart_windows_search(skip_delay=args.now)