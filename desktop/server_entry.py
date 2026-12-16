"""Entry point for the engine bundled inside the desktop app (PyInstaller)."""
import sys

from promise_keeper.cli import main

if __name__ == "__main__":
    sys.exit(main())
