"""Kuzmix AI — Windows Setup.

A self-contained installer: it carries the whole desktop app inside this
single .exe, copies it to the user's Programs folder, creates shortcuts,
registers an uninstaller in Apps & Features, and (optionally) launches it.

Modes
  (no args)     interactive setup wizard
  /S            silent install to the default location
  /uninstall    uninstall (also exposed as "Uninstall Kuzmix AI.exe")
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import winreg
from pathlib import Path

APP_NAME = "Kuzmix AI"
APP_VERSION = "2.0.6"
PUBLISHER = "The Kreadive Galaxy"
EXE_NAME = "Kuzmix AI.exe"

DEFAULT_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / APP_NAME
DESKTOP = Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop"
START_MENU = (
    Path(os.environ.get("APPDATA", Path.home()))
    / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME
)
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def payload_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "payload"


def app_exe(install_dir: Path) -> Path:
    return install_dir / EXE_NAME


def run_powershell(script: str, env: dict | None = None) -> None:
    """Run a small PowerShell script from a temp file (no quoting traps)."""
    fd, path = tempfile.mkstemp(suffix=".ps1")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
            f.write(script)
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
            check=False,
            env=env or os.environ.copy(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def make_shortcut(link: Path, install_dir: Path) -> None:
    target = app_exe(install_dir)
    icon = install_dir / "kuzmix.ico"
    link.parent.mkdir(parents=True, exist_ok=True)
    # Values travel through the environment, never interpolated into the
    # script text — a path containing quotes cannot break out of the script.
    env = dict(
        os.environ,
        KUZMIX_LNK=str(link),
        KUZMIX_TARGET=str(target),
        KUZMIX_DIR=str(install_dir),
        KUZMIX_ICON=str(icon),
    )
    script = """
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut($env:KUZMIX_LNK)
$s.TargetPath = $env:KUZMIX_TARGET
$s.WorkingDirectory = $env:KUZMIX_DIR
$s.IconLocation = $env:KUZMIX_ICON
$s.Description = 'Kuzmix AI - offline study assistant'
$s.Save()
"""
    run_powershell(script, env)


def register_uninstaller(install_dir: Path) -> None:
    uninstaller = install_dir / "Uninstall Kuzmix AI.exe"
    icon = install_dir / "kuzmix.ico"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, f"{APP_NAME} {APP_VERSION}")
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(icon))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{uninstaller}" /uninstall')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def remove_uninstaller_key() -> None:
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
    except OSError:
        pass


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def install(install_dir: Path, progress=None) -> None:
    src = payload_dir()
    if not src.exists():
        raise RuntimeError("Installer payload is missing. Download the setup file again.")

    total = dir_size(src) or 1
    done = 0
    install_dir.mkdir(parents=True, exist_ok=True)

    for root, _dirs, files in os.walk(src):
        rel = Path(root).relative_to(src)
        dest_root = install_dir / rel
        dest_root.mkdir(parents=True, exist_ok=True)
        for name in files:
            s = Path(root) / name
            d = dest_root / name
            try:
                shutil.copy2(s, d)
                done += s.stat().st_size
            except OSError:
                pass
            if progress:
                progress(min(0.99, done / total))

    # Icon + uninstaller
    ico = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "kuzmix.ico"
    if ico.exists():
        shutil.copy2(ico, install_dir / "kuzmix.ico")

    make_shortcut(DESKTOP / f"{APP_NAME}.lnk", install_dir)
    make_shortcut(START_MENU / f"{APP_NAME}.lnk", install_dir)
    register_uninstaller(install_dir)
    if progress:
        progress(1.0)


def uninstall(quiet: bool = False) -> None:
    install_dir = DEFAULT_DIR
    # Prefer the registered location (the user may have chosen another folder).
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            loc, _ = winreg.QueryValueEx(key, "InstallLocation")
            if loc:
                install_dir = Path(loc)
    except OSError:
        pass

    for link in (DESKTOP / f"{APP_NAME}.lnk", START_MENU / f"{APP_NAME}.lnk"):
        try:
            link.unlink()
        except OSError:
            pass
    try:
        START_MENU.rmdir()
    except OSError:
        pass

    remove_uninstaller_key()

    # Delete files, but not this running executable; schedule the rest.
    if install_dir.exists():
        for item in install_dir.iterdir():
            if item.name.lower().startswith("uninstall"):
                continue
            try:
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink()
            except OSError:
                pass

    try:
        subprocess.Popen(
            ["cmd", "/c", "ping 127.0.0.1 -n 3 >nul & "
             f'rmdir /s /q "{install_dir}" & del /q "{Path(sys.executable)}"'],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        pass


# --------------------------------------------------------------------------
# wizard
# --------------------------------------------------------------------------

def run_wizard() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    BG, SURFACE, FG, MUTED, ORANGE = "#0A0A0F", "#14141C", "#F9FAFB", "#9CA3AF", "#FF8C00"

    root = tk.Tk()
    root.title(f"{APP_NAME} Setup")
    root.configure(bg=BG)
    root.geometry("560x330")
    root.resizable(False, False)
    try:
        ico = Path(getattr(sys, "_MEIPASS", ".")) / "kuzmix.ico"
        if ico.exists():
            root.iconbitmap(default=str(ico))
    except Exception:
        pass

    header = tk.Frame(root, bg=BG)
    header.pack(fill="x", padx=26, pady=(22, 6))
    tk.Label(header, text=APP_NAME, bg=BG, fg=ORANGE,
             font=("Segoe UI", 20, "bold")).pack(anchor="w")
    tk.Label(header, text=f"Offline study assistant · version {APP_VERSION}",
             bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 0))

    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=26, pady=(14, 0))

    tk.Label(body, text="Install location", bg=BG, fg=MUTED,
             font=("Segoe UI", 9)).pack(anchor="w")
    row = tk.Frame(body, bg=BG)
    row.pack(fill="x", pady=(4, 0))

    path_var = tk.StringVar(value=str(DEFAULT_DIR))
    entry = tk.Entry(row, textvariable=path_var, bg=SURFACE, fg=FG,
                     insertbackground=FG, relief="flat", font=("Segoe UI", 10))
    entry.pack(side="left", fill="x", expand=True, ipady=6)

    def browse():
        chosen = filedialog.askdirectory(initialdir=str(DEFAULT_DIR.parent))
        if chosen:
            path_var.set(str(Path(chosen) / APP_NAME))

    tk.Button(row, text="Browse", command=browse, bg=SURFACE, fg=FG,
              activebackground="#1C1C28", activeforeground=FG, relief="flat",
              font=("Segoe UI", 9), padx=12, cursor="hand2").pack(side="left", padx=(8, 0))

    launch_var = tk.BooleanVar(value=True)
    desktop_var = tk.BooleanVar(value=True)
    tk.Checkbutton(body, text="Launch Kuzmix AI after installing", variable=launch_var,
                   bg=BG, fg=FG, selectcolor=SURFACE, activebackground=BG,
                   activeforeground=FG, font=("Segoe UI", 9)).pack(anchor="w", pady=(12, 0))
    tk.Checkbutton(body, text="Create a Desktop shortcut", variable=desktop_var,
                   bg=BG, fg=FG, selectcolor=SURFACE, activebackground=BG,
                   activeforeground=FG, font=("Segoe UI", 9)).pack(anchor="w")

    status = tk.Label(body, text="Ready to install.", bg=BG, fg=MUTED,
                      font=("Segoe UI", 9))
    status.pack(anchor="w", pady=(12, 4))

    bar = ttk.Progressbar(body, mode="determinate", maximum=100)
    bar.pack(fill="x")

    buttons = tk.Frame(root, bg=BG)
    buttons.pack(fill="x", padx=26, pady=16)

    def start_install():
        target = Path(path_var.get().strip() or DEFAULT_DIR)
        install_btn.config(state="disabled", bg="#4A3418")
        status.config(text="Installing…")

        def progress(v: float):
            bar["value"] = v * 100
            root.update_idletasks()

        def worker():
            try:
                install(target, progress)
                if not desktop_var.get():
                    try:
                        (DESKTOP / f"{APP_NAME}.lnk").unlink()
                    except OSError:
                        pass
                root.after(0, lambda: finish(target))
            except Exception as exc:  # noqa: BLE001
                root.after(0, lambda: fail(exc))

        threading.Thread(target=worker, daemon=True).start()

    def finish(target: Path):
        bar["value"] = 100
        status.config(text="Installed successfully.", fg="#34D399")
        install_btn.config(text="Close", state="normal", bg=ORANGE)
        install_btn.config(command=root.destroy)
        if launch_var.get():
            try:
                subprocess.Popen([str(app_exe(target))], cwd=str(target))
            except OSError:
                pass
        messagebox.showinfo(
            APP_NAME,
            f"{APP_NAME} is installed.\n\nOpen it from the Desktop or Start Menu.",
        )

    def fail(exc: Exception):
        status.config(text="Installation failed.", fg="#F87171")
        install_btn.config(state="normal", bg=ORANGE)
        messagebox.showerror(APP_NAME, f"Installation failed:\n\n{exc}")

    install_btn = tk.Button(buttons, text="Install", command=start_install,
                            bg=ORANGE, fg="#0A0A0F", activebackground="#FF9D1F",
                            relief="flat", font=("Segoe UI", 10, "bold"),
                            padx=26, pady=8, cursor="hand2")
    install_btn.pack(side="right")
    tk.Button(buttons, text="Cancel", command=root.destroy, bg=SURFACE, fg=FG,
              activebackground="#1C1C28", activeforeground=FG, relief="flat",
              font=("Segoe UI", 10), padx=20, pady=8,
              cursor="hand2").pack(side="right", padx=(0, 8))

    root.mainloop()
    return 0


def main() -> int:
    args = [a.lower() for a in sys.argv[1:]]
    if "/uninstall" in args or "--uninstall" in args:
        uninstall(quiet=True)
        return 0
    if "/s" in args or "--silent" in args:
        try:
            install(DEFAULT_DIR)
            return 0
        except Exception:
            return 1
    return run_wizard()


if __name__ == "__main__":
    sys.exit(main())
