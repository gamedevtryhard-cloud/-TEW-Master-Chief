# TEW Master Chief V1.0

Developed by GameDevTryHard.

Source code for the Master Chief character replacement mod installer for The Evil Within.

## Source Code

- `TEW_Master_Chief_All_Chapters.py` — Resource replacement, archive validation and backups.
- `Build_Master_Chief_Nexus.py` — Installer interface, resource packaging and executable compilation.

## Build Instructions

1. Install Python 3 on Windows.
2. Install PyInstaller using `py -m pip install pyinstaller`.
3. Place both Python scripts in the same directory.
4. Ensure the working Master Chief Chapter 3 archive is installed.
5. Run `py Build_Master_Chief_Nexus.py`.

The build generates `TEW_Master_Chief_v1.0_Nexus.zip`.

## Installer Functionality

- Character resource replacement.
- SHA-256 resource verification.
- Automatic backups.
- Compatibility checking.
- Original file restoration.

Game archives and character assets are not included in this repository.

## Credits

GameDevTryHard — Mod development and testing.

Abel (Sketchfab) — Master Chief model and textures.

Bungie and Microsoft — Original Halo character and design.

Tango Gameworks — The Evil Within.
