"""Lenh `jdtls` cho plugin jdtls-lsp (UNIX-JavaSPlugin-Agents).

install.py tai Eclipse JDT.LS (va JRE 25 neu Java tren PATH < 25) vao data_dir(); lenh nay chay
<data>/jdtls/bin/jdtls voi JAVA_HOME tro toi JRE 25 do. Java mac dinh cua may khong bi doi.
Cai bang `uv tool install` de co file .exe that: Claude Code tren Windows khong chay LSP qua .cmd/.bat.
Giu data_dir() khop voi install.py.
"""
import os
import subprocess
import sys
from pathlib import Path


def data_dir():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "javasplugin"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "javasplugin"


def main():
    base = data_dir()
    jre = base / "jre-25"
    if (jre / "Contents" / "Home").is_dir():  # bo cuc JRE tren macOS
        jre = jre / "Contents" / "Home"
    env = dict(os.environ)
    if (jre / "bin").is_dir():
        env["JAVA_HOME"] = str(jre)
    launcher = base / "jdtls" / "bin" / "jdtls"
    if not launcher.is_file():
        sys.exit("jdtls chua duoc cai: chay lai install.py cua UNIX-JavaSPlugin-Agents")
    cmd = [sys.executable, str(launcher)] + sys.argv[1:]
    if os.name == "nt":
        sys.exit(subprocess.call(cmd, env=env))
    os.execve(sys.executable, cmd, env)  # POSIX: thay tien trinh, tin hieu di thang toi jdtls


if __name__ == "__main__":
    main()
