"""Small standalone uninstaller that ships inside the app folder.

Registered in Apps & Features by the setup program. Removes shortcuts,
the registry entry and the installation directory, then deletes itself.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tkinter as tk
import winreg
from pathlib import Path
from tkinter import messagebox

APP_NAME = "Kuzmix AI"
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"
DESKTOP = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
START_MENU = (
    Path(os.environ.get("APPDATA", Path.home()))
    / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
)


def registered_location() -> Path | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            loc, _ = winreg.QueryValueEx(key, "InstallLocation")
            return Path(loc) if loc else None
    except OSError:
        return None


def remove_all(install_dir: Path) -> None:
    # Safety: never wipe a folder that is not a Kuzmix AI installation.
    if not (install_dir / "Kuzmix AI.exe").exists():
        return
    if install_dir == Path(install_dir.anchor) or "windows" in str(install_dir).lower():
        return

    for link in (DESKTOP / f"{APP_NAME}.lnk", START_MENU / f"{APP_NAME}.lnk"):
        try:
            link.unlink()
        except OSError:
            pass
    try:
        START_MENU.rmdir()
    except OSError:
        pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass

    if install_dir.exists():
        for item in install_dir.iterdir():
            try:
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink()
            except OSError:
                pass

    subprocess.Popen(
        ["cmd", "/c", "ping 127.0.0.1 -n 3 >nul & "
         f'rmdir /s /q "{install_dir}" & del /q "{Path(sys.executable)}"'],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main() -> int:
    install_dir = registered_location() or Path(sys.executable).resolve().parent
    quiet = any(a.lower() in ("/s", "/silent") for a in sys.argv[1:])

    if not quiet:
        root = tk.Tk()
        root.withdraw()
        if not messagebox.askyesno(
            APP_NAME,
            f"Remove {APP_NAME} from this computer?\n\n"
            f"Folder: {install_dir}\n\n"
            "Your chat history in %APPDATA%\\KuzmixAI is kept.",
        ):
            return 0
        root.destroy()

    remove_all(install_dir)
    if not quiet:
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(APP_NAME, f"{APP_NAME} has been removed.")
        root.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
