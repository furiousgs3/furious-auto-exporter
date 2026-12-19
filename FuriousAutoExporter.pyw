"""Entry point for the packaged launcher (PyInstaller)."""
import sys
from fae.gui.main import run

if __name__ == "__main__":
    sys.exit(run())
