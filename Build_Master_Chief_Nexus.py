
import sys
import json
import shutil
import tempfile
import subprocess
import importlib.util
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
CORE = HERE / "TEW_Master_Chief_All_Chapters.py"

INSTALLER = r'''
import os
import json
import mmap
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from zipfile import ZipFile
import chief_core as core

root = tk.Tk()
root.title("Master Chief - The Evil Within Edition")
root.geometry("650x520")
root.configure(bg="#19251b")

base = tk.StringVar(value=str(core.BASE))

def browse():
    folder = filedialog.askdirectory()
    if folder:
        p = Path(folder)
        if (p / "base").is_dir():
            p = p / "base"
        base.set(str(p))

def log(message):
    output.insert("end", message + "\n")
    output.see("end")
    root.update_idletasks()

def load_payload():
    folder = Path(__file__).resolve().parent
    result = {}

    with ZipFile(folder / "payload.zip") as z:
        sizes = json.loads(z.read("sizes.json"))

        for label in core.TARGETS:
            blob = z.read(label + ".bin")

            if core.sha(blob) != core.DONOR_HASHES[label]:
                raise ValueError("Invalid payload: " + label)

            result[label] = (blob, sizes[label])

    return result

def inspect(path):
    statuses = []

    with path.open("rb") as f:
        with mmap.mmap(
            f.fileno(), 0, access=mmap.ACCESS_READ
        ) as data:

            _, _, _, rows, targets = core.parse(data)

            for label in core.TARGETS:
                if label not in targets:
                    return "INCOMPATIBLE"

                _, off, size, decoded = rows[targets[label]]
                digest = core.sha(data[off:off + size])

                if digest == core.DONOR_HASHES[label]:
                    statuses.append("MODDED")
                elif digest in core.ORIGINAL_HASHES[label]:
                    statuses.append("ORIGINAL")
                else:
                    return "INCOMPATIBLE"

    if all(s == "MODDED" for s in statuses):
        return "INSTALLED"

    return "COMPATIBLE"

def run(action):
    folder = Path(base.get())

    if not folder.is_dir():
        messagebox.showerror("Error", "Select your game folder.")
        return

    if action == "install":
        if not messagebox.askyesno(
            "Install",
            "Close the game before continuing. Install Master Chief?"
        ):
            return

    if action == "restore":
        if not messagebox.askyesno(
            "Restore",
            "Restore original backed-up archives? "
            "Later changes to these archives will be overwritten."
        ):
            return

    for button in buttons:
        button.config(state="disabled")

    output.delete("1.0", "end")

    backups = folder.parent / "MASTER_CHIEF_BACKUPS"

    names = list(dict.fromkeys(
        core.CHAPTERS + [Path(core.SOURCE).stem]
    ))

    try:
        donor = load_payload()

        for name in names:
            path = folder / (name + ".tangoresource")
            backup = backups / path.name

            if not path.exists():
                log(name + ": NOT FOUND")
                continue

            try:
                if action == "check":
                    result = inspect(path)

                elif action == "install":
                    result = core.patch_archive(
                        path, donor, backups
                    )

                else:
                    if not backup.exists():
                        result = "NO BACKUP"
                    elif inspect(path) != "INSTALLED":
                        result = "SKIPPED: Unexpected current file"
                    elif inspect(backup) != "COMPATIBLE":
                        result = "SKIPPED: Invalid backup"
                    else:
                        os.replace(backup, path)
                        result = "RESTORED"

                log(name + ": " + result)

            except Exception as e:
                log(name + ": SKIPPED - " + str(e))

        log("\nOperation complete. Review results above.")

    except Exception as e:
        log("ERROR: " + str(e))

    finally:
        for button in buttons:
            button.config(state="normal")

tk.Label(
    root,
    text="GAMEDEVTRYHARD PRESENTS",
    bg="#19251b",
    fg="#a7bf96",
    font=("Segoe UI", 10)
).pack(pady=(15, 0))

tk.Label(
    root,
    text="MASTER CHIEF",
    bg="#19251b",
    fg="white",
    font=("Segoe UI", 28, "bold")
).pack()

tk.Label(
    root,
    text="THE EVIL WITHIN EDITION | V1.0",
    bg="#19251b",
    fg="#a7bf96"
).pack()

frame = tk.Frame(root, bg="#19251b")
frame.pack(fill="x", padx=20, pady=15)

tk.Entry(frame, textvariable=base).pack(
    side="left", fill="x", expand=True
)

tk.Button(
    frame, text="Browse", command=browse
).pack(side="right", padx=5)

buttons = []

for label, action in [
    ("INSTALL MASTER CHIEF", "install"),
    ("RESTORE ORIGINAL GAME", "restore"),
    ("CHECK COMPATIBILITY", "check")
]:
    button = tk.Button(
        root,
        text=label,
        bg="#769453",
        fg="white",
        font=("Segoe UI", 11, "bold"),
        command=lambda a=action: run(a)
    )

    button.pack(fill="x", padx=20, pady=4)
    buttons.append(button)

output = tk.Text(
    root,
    height=12,
    bg="#101810",
    fg="#c6e2b8",
    font=("Consolas", 9)
)

output.pack(
    fill="both", expand=True, padx=20, pady=15
)

root.mainloop()
'''

README = """MASTER CHIEF - THE EVIL WITHIN EDITION
Version 1.0
Presented by GameDevTryHard

INSTALLATION
1. Extract the ZIP.
2. Close The Evil Within.
3. Open Master_Chief_Installer.exe.
4. Select the game's base folder if needed.
5. Click INSTALL MASTER CHIEF.
6. Review the installation results.

UNINSTALLATION
Open the installer and click RESTORE ORIGINAL GAME.

BACKUPS
Original archives are stored in MASTER_CHIEF_BACKUPS
inside the game's main installation folder.
Keep this folder until you uninstall the mod.

COMPATIBILITY
Designed for the supported original resource hashes.
Unknown archive versions are automatically skipped.
Other character mods may conflict.
Only archives reported as installed have been modified.

No Python installation required for players.
"""

def main():
    if not CORE.exists():
        raise FileNotFoundError(
            "Place this builder beside the working patcher."
        )

    spec = importlib.util.spec_from_file_location(
        "chief_core", CORE
    )

    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)

    print("Extracting verified Master Chief resources...")

    donor = core.get_donor(
        core.BASE / core.SOURCE
    )

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)

        shutil.copy2(CORE, work / "chief_core.py")

        installer = work / "installer.py"
        installer.write_text(INSTALLER, encoding="utf-8")

        payload = work / "payload.zip"

        with ZipFile(payload, "w", ZIP_DEFLATED) as z:
            sizes = {}

            for label, (blob, decoded) in donor.items():
                z.writestr(label + ".bin", blob)
                sizes[label] = decoded

            z.writestr("sizes.json", json.dumps(sizes))

        print("Compiling standalone Windows installer...")

        subprocess.run([
            sys.executable,
            "-m", "PyInstaller",
            "--noconfirm",
            "--onefile",
            "--windowed",
            "--name", "Master_Chief_Installer",
            "--add-data", str(payload) + ";.",
            "--distpath", str(work / "dist"),
            "--workpath", str(work / "build"),
            "--specpath", str(work),
            str(installer)
        ], check=True)

        exe = (
            work / "dist" / "Master_Chief_Installer.exe"
        )

        output = HERE / "TEW_Master_Chief_v1.0_Nexus.zip"

        with ZipFile(output, "w", ZIP_DEFLATED) as z:
            z.write(exe, exe.name)
            z.writestr("README.txt", README)

        print("\nBUILD COMPLETE")
        print("Nexus package:", output)
        print("Size:", round(
            output.stat().st_size / 1048576, 2
        ), "MB")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", e)
    finally:
        input("\nPress Enter to close...")
