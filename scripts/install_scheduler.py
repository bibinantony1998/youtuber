"""Stage 7 helper: install or remove a daily macOS LaunchAgent scheduler for run.py."""

from __future__ import annotations

import argparse
import os
import plistlib
import subprocess
from pathlib import Path

from core.config import PROJECT_ROOT

LABEL = "com.youtuber.shorts.daily"


def install_launchd(
    hour: int = 9,
    minute: int = 0,
    on_login: bool = True,
    dry_run_desktop: bool = False,
) -> Path:
    """Create and load a macOS LaunchAgent plist running run.py once per day on login/wake."""
    python_bin = PROJECT_ROOT / ".venv" / "bin" / "python"
    run_py = PROJECT_ROOT / "run.py"
    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    plist_dir = Path.home() / "Library" / "LaunchAgents"
    plist_dir.mkdir(parents=True, exist_ok=True)
    plist_path = plist_dir / f"{LABEL}.plist"

    program_args = [str(python_bin), str(run_py), "--daily-once"]
    if dry_run_desktop:
        program_args.extend(["--dry-run", "--copy-to", str(Path.home() / "Desktop")])

    env_path = f"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:{os.environ.get('PATH', '')}"
    plist_data = {
        "Label": LABEL,
        "ProgramArguments": program_args,
        "WorkingDirectory": str(PROJECT_ROOT),
        "StartCalendarInterval": {"Hour": hour, "Minute": minute},
        "StandardOutPath": str(logs_dir / "scheduler_stdout.log"),
        "StandardErrorPath": str(logs_dir / "scheduler_stderr.log"),
        "EnvironmentVariables": {"PATH": env_path},
        "RunAtLoad": on_login,
    }

    with plist_path.open("wb") as fh:
        plistlib.dump(plist_data, fh)

    subprocess.run(["launchctl", "unload", str(plist_path)], stderr=subprocess.DEVNULL)
    subprocess.run(["launchctl", "load", str(plist_path)], check=True)
    return plist_path


def uninstall_launchd() -> None:
    plist_path = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    if plist_path.exists():
        subprocess.run(["launchctl", "unload", str(plist_path)], stderr=subprocess.DEVNULL)
        plist_path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description="Configure daily macOS LaunchAgent scheduler for run.py.")
    parser.add_argument("--time", type=str, default="09:00", help="Daily time in HH:MM (24-hour local time)")
    parser.add_argument("--no-login", action="store_true", help="Do not trigger on login/laptop boot")
    parser.add_argument(
        "--dry-run-desktop",
        action="store_true",
        help="Run in dry-run mode saving each daily Short to ~/Desktop (no YouTube upload)",
    )
    parser.add_argument("--uninstall", action="store_true", help="Remove the LaunchAgent")
    args = parser.parse_args()

    if args.uninstall:
        uninstall_launchd()
        print(f"Removed LaunchAgent {LABEL}.")
        return

    parts = args.time.strip().split(":")
    if len(parts) != 2:
        raise ValueError("Time must be HH:MM in 24-hour format (e.g. 09:00 or 18:30).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Hour must be 0-23 and minute 0-59.")

    plist_path = install_launchd(hour, minute, on_login=not args.no_login, dry_run_desktop=args.dry_run_desktop)
    mode = "on login/boot + daily" if not args.no_login else f"daily at {hour:02d}:{minute:02d}"
    dest = "dry-run -> ~/Desktop" if args.dry_run_desktop else "live YouTube upload"
    print(f"Installed & loaded LaunchAgent ({mode}, {dest}): {plist_path}")


if __name__ == "__main__":
    main()
