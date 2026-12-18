# -*- coding: utf-8 -*-
"""打包脚本：生成单文件绿色版 exe（无控制台窗口）。"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "dist")       # -> dist/Desk Toolbelt.exe
NAME = "Desk Toolbelt"

def main():
    # 1) 图标
    subprocess.check_call([sys.executable, os.path.join(HERE, "make_icon.py")])

    # 2) 清理
    for d in ("build", "dist"):
        p = os.path.join(HERE, d)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
    spec = os.path.join(HERE, NAME + ".spec")
    if os.path.exists(spec):
        os.remove(spec)

    # 3) 打包
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile", "--windowed",
        "--name", NAME,
        "--icon", os.path.join(HERE, "assets", "icon.ico"),
        "--add-data", os.path.join(HERE, "assets", "icon.ico") + ";assets",
        "--hidden-import", "pystray._win32",
        "--collect-submodules", "langs",
        "--hidden-import", "PIL.ImageTk",
        "--exclude-module", "numpy",
        "--exclude-module", "matplotlib",
        "--exclude-module", "pandas",
        "--exclude-module", "unittest",
        "--exclude-module", "pydoc",
        os.path.join(HERE, "app.py"),
    ]
    print(" ".join(cmd))
    subprocess.check_call(cmd, cwd=HERE)

    # 4) 输出
    src = os.path.join(HERE, "dist", NAME + ".exe")
    os.makedirs(OUT, exist_ok=True)
    dst = os.path.join(OUT, NAME + ".exe")
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copy2(src, dst)
    size = os.path.getsize(dst) / 1024 / 1024
    print("\nOK -> %s  (%.1f MB)" % (dst, size))


if __name__ == "__main__":
    main()
