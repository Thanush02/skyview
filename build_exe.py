"""Build a standalone Windows/macOS/Linux executable with PyInstaller.

    pip install pyinstaller
    python build_exe.py

The result is in dist/SkyView (run SkyView.exe). User data is kept in ~/.skyview.
"""
import subprocess
import sys
from pathlib import Path

import customtkinter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from components.graphics import logo_image  # noqa: E402

assets = ROOT / "assets"
assets.mkdir(exist_ok=True)
logo_image(256).save(assets / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

sep = ";" if sys.platform.startswith("win") else ":"
cmd = [
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "SkyView",
    "--icon", str(assets / "icon.ico"),
    "--add-data", f"{Path(customtkinter.__file__).parent}{sep}customtkinter",
    "--hidden-import", "PIL._tkinter_finder",
    str(ROOT / "main.py"),
]
print(" ".join(cmd))
raise SystemExit(subprocess.call(cmd))
