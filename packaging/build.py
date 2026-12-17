"""Shared local and CI build script for standalone SmartPower.exe."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "packaging" / "smart_power.spec"
ICON_PATH = ROOT / "assets" / "smart_power.ico"
DIST_DIR = ROOT / "dist"
EXE_PATH = DIST_DIR / "SmartPower.exe"
CHECKSUM_PATH = DIST_DIR / "SHA256SUMS.txt"


def _package_version() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    import smart_power

    return smart_power.__version__


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_smoke_checks(exe_path: Path, version: str) -> None:
    # 1. Verify --version flag output and zero _MEI warnings.
    ver = subprocess.run(
        [str(exe_path), "--version"],
        cwd=str(exe_path.parent),
        capture_output=True,
        text=True,
        timeout=30,
    )
    if ver.returncode != 0:
        raise RuntimeError(f"--version failed ({ver.returncode}): {ver.stdout}{ver.stderr}")
    expected = f"Smart Power {version}"
    if ver.stdout.strip() != expected:
        raise RuntimeError(f"Expected {expected!r}, got {ver.stdout.strip()!r}")
    if "_MEI" in (ver.stdout + ver.stderr):
        raise RuntimeError(f"Unexpected _MEI warning in --version output: {ver.stderr}")

    # 2. Isolated dry-run --worker smoke check using temporary LOCALAPPDATA (never touches real state).
    with tempfile.TemporaryDirectory(prefix="smart_power_smoke_") as tmp:
        state_dir = Path(tmp) / "SmartPower"
        state_dir.mkdir(parents=True, exist_ok=True)
        state_file = state_dir / "state.json"
        now = datetime.now()
        target = now + timedelta(seconds=1)
        target_iso = target.isoformat(timespec="seconds")
        state_payload = {
            "version": 1,
            "schedule_id": "smoke-001",
            "action": "lock",
            "mode": "relative",
            "target_time_iso": target_iso,
            "created_at_iso": now.isoformat(timespec="seconds"),
            "status": "armed",
            "grace_period_granted": False,
            "original_target_iso": None,
            "worker_pid": None,
            "error_message": None,
        }
        state_file.write_text(json.dumps(state_payload, indent=2), encoding="utf-8")

        env = dict(os.environ)
        env["LOCALAPPDATA"] = tmp
        env["SMART_POWER_DRY_RUN"] = "1"
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        worker_res = subprocess.run(
            [
                str(exe_path),
                "--worker",
                "--schedule-id", "smoke-001",
                "--action", "lock",
                "--target", target_iso,
                "--mode", "relative",
            ],
            cwd=str(exe_path.parent),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if worker_res.returncode != 0:
            raise RuntimeError(f"--worker smoke failed ({worker_res.returncode}): {worker_res.stdout}{worker_res.stderr}")
        if "_MEI" in (worker_res.stdout + worker_res.stderr):
            raise RuntimeError(f"Unexpected _MEI warning in --worker output: {worker_res.stderr}")
        persisted = json.loads(state_file.read_text(encoding="utf-8"))
        if persisted.get("status") != "completed":
            raise RuntimeError(f"Expected completed worker status, got: {persisted!r}")


def main() -> int:
    if not ICON_PATH.is_file():
        print(f"Missing icon asset: {ICON_PATH}", file=sys.stderr)
        return 1
    if not SPEC_PATH.is_file():
        print(f"Missing PyInstaller spec: {SPEC_PATH}", file=sys.stderr)
        return 1

    version = _package_version()
    cmd = [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", str(SPEC_PATH)]
    print("Building SmartPower.exe...")
    build = subprocess.run(cmd, cwd=str(ROOT))
    if build.returncode != 0:
        return build.returncode
    if not EXE_PATH.is_file():
        print(f"Build completed but executable is missing: {EXE_PATH}", file=sys.stderr)
        return 1

    print("Running standalone smoke checks...")
    _run_smoke_checks(EXE_PATH, version)

    digest = _sha256_file(EXE_PATH)
    CHECKSUM_PATH.write_text(f"{digest}  {EXE_PATH.name}\n", encoding="utf-8")
    size_mb = EXE_PATH.stat().st_size / (1024 * 1024)
    print(f"Built: {EXE_PATH} ({size_mb:.2f} MB)")
    print(f"SHA256: {digest}")
    print(f"Checksums: {CHECKSUM_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
