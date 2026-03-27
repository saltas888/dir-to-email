"""Build script to create standalone executable."""

import subprocess
import sys
import platform


def main():
    # Install PyInstaller if not present
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    name = "MonthlyEmailSender"
    sep = ";" if platform.system() == "Windows" else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        f"--name={name}",
        f"--add-data=config.py{sep}.",
        f"--add-data=sender.py{sep}.",
        "main.py",
    ]

    print(f"Building {name}...")
    print(f"Command: {' '.join(cmd)}")
    subprocess.check_call(cmd)
    print(f"\nDone! Find your executable in the 'dist/' folder.")


if __name__ == "__main__":
    main()
