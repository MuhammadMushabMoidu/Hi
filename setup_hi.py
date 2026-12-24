"""Prepare a local environment with the system Python and start Hi."""
from pathlib import Path
import os
import subprocess
import sys
import venv

base = Path(__file__).resolve().parent
os.chdir(base)
env = base / ".venv"
python = str(env / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))


def call(*args):
    return subprocess.call([python,"-m",*args])


def main():
    if not Path(python).is_file():
        print("Preparing Python environment...",flush=True)
        venv.create(env,with_pip=True)
    probe = subprocess.run([python,"-c","from playwright.sync_api import sync_playwright; import importlib.metadata as m; assert m.version('playwright')=='1.62.0'"],capture_output=True)
    if probe.returncode and call("pip","install","--disable-pip-version-check","-r","requirements.txt"):
        sys.exit("Dependency installation failed. Check your connection to PyPI.")
    if call("app","--browser-test"):
        if os.getenv("BROWSER_CHANNEL"):
            sys.exit("The selected BROWSER_CHANNEL did not launch. Clear it and try again.")
        print("Installing Chromium...",flush=True)
        if call("playwright","install","chromium") or call("app","--browser-test"):
            sys.exit("Cannot start a browser. Install Chrome or Edge and try again.")
    return call("app",*(sys.argv[1:] or ["--open"]))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
    except OSError as exc:
        sys.exit(f"Setup failed ({type(exc).__name__}). Extract to a writable folder and retry.")
