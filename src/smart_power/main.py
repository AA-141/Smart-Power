"""Command-line entry point with frozen worker dispatch and global safety boundaries."""
from __future__ import annotations

import os
import sys
from typing import Optional, Sequence

from . import __version__
from .core import logging_utils


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        # Dispatch hidden worker before importing Rich/TUI to keep background footprint minimal.
        if args and args[0] == "--worker":
            from .worker import worker_main

            return worker_main(args[1:])
        if "--version" in args or "-V" in args:
            print(f"Smart Power {__version__}")
            return 0
        unknown = [arg for arg in args if arg != "--dry-run"]
        if unknown:
            print("Usage: SmartPower [--dry-run] [--version]")
            return 2
        if "--dry-run" in args:
            os.environ["SMART_POWER_DRY_RUN"] = "1"

        from .tui.app import run

        return run()
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # noqa: BLE001 - boundary converts crashes to English output
        log_path = logging_utils.log_exception("main", exc)
        print(f"Smart Power encountered an error: {exc}")
        print("No power action was executed. Please retry with valid input.")
        print(f"Log file: {log_path}")
        if getattr(sys, "frozen", False) and sys.stdin is not None and sys.stdin.isatty():
            try:
                input("Press Enter to exit...")
            except (EOFError, KeyboardInterrupt):
                pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
