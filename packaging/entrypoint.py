"""PyInstaller entrypoint that runs Smart Power via its package main()."""
from smart_power.main import main

if __name__ == "__main__":
    raise SystemExit(main())
