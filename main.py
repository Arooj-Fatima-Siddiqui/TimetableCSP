"""
main.py  -  START HERE.  Right-click this file in PyCharm and choose "Run 'main'".

It opens the app window. If a library is missing it installs it for you
(into the same Python that PyCharm is using).
"""

import subprocess
import sys

try:
    import tkinter  # noqa: F401  (comes with Python on Windows and macOS)
except ImportError:
    sys.exit("Tkinter is missing. On Windows re-install Python and tick 'tcl/tk and IDLE'. "
             "On Ubuntu run:  sudo apt install python3-tk")

NEEDED = ["pandas", "openpyxl", "reportlab", "matplotlib"]
missing = []
for name in NEEDED:
    try:
        __import__(name)
    except ImportError:
        missing.append(name)
if missing:
    print("Installing missing libraries:", ", ".join(missing), "(only the first time, please wait)...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                           "--quiet", *missing])

from ui.app import run

if __name__ == "__main__":
    run()
