#!/usr/bin/env python3
"""Bo cai UNIX-JavaSPlugin-Agents: cai agent kit vao cau hinh Claude Code cap user (~/.claude).

  python install.py --check      chi kiem tra may, khong sua gi
  python install.py --dry-run    in cac buoc se lam, khong sua gi
  python install.py              cai (chay lai bao nhieu lan cung duoc)

MySQL MCP (tuy chon): --mysql-host H [--mysql-port 3306] --mysql-user U --mysql-db D,
mat khau lay tu bien moi truong MYSQL_PWD (khong truyen qua co dong lenh).
Linux/macOS: dung python3 thay cho python. Chi dung thu vien chuan.
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from urllib.parse import quote
from pathlib import Path

REPO = Path(__file__).resolve().parent
PAYLOAD = REPO / "payload"
HOME = Path.home()
CLAUDE_DIR = HOME / ".claude"
CLAUDE_JSON = HOME / ".claude.json"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"

MARKETPLACES = {  # ten marketplace -> repo GitHub
    "superpowers-marketplace": "obra/superpowers-marketplace",
    "claude-code-workflows": "wshobson/agents",
    "claude-plugins-official": "anthropics/claude-plugins-official",
    "karellen-plugins": "karellen/claude-plugins",
}
PLUGINS = [
    "superpowers@superpowers-marketplace",
    "jvm-languages@claude-code-workflows",
    "backend-development@claude-code-workflows",
    "database-design@claude-code-workflows",
    "database-migrations@claude-code-workflows",
    "database-cloud-optimization@claude-code-workflows",
    "developer-essentials@claude-code-workflows",
    "jdtls-lsp@claude-plugins-official",
    "karellen-jdb-mcp@karellen-plugins",
]
FILES = [  # duong dan trong payload/ == duong dan trong ~/.claude/
    "skills/karpathy-guidelines/SKILL.md",
    "skills/java-support/SKILL.md",
    "hooks/session_handoff.py",
    "statusline.py",
]
CODEGRAPH_NPM = "@colbymchenry/codegraph"
DBHUB_PKG, DBHUB_VER = "@bytebase/dbhub", "1.6.1"
JDB_MCP = "karellen-jdb-mcp==0.1.2"
# karellen-jdb-mcp 0.1.2 chay `jdb -attach host:port`; tren Windows -attach dung shared memory nen luon loi.
JDB_ATTACH_OLD = 'cmd = [jdb_path, "-attach", "%s:%d" % (host, port)]'
JDB_ATTACH_NEW = 'cmd = [jdb_path, "-connect", "com.sun.jdi.SocketAttach:hostname=%s,port=%d" % (host, port)]  # javasplugin'
MAVEN_IMAGE = "arvindand/maven-tools-mcp:3.2.4"
JDTLS_URL = "https://download.eclipse.org/jdtls/snapshots/jdt-language-server-latest.tar.gz"
JRE_URL = "https://api.adoptium.net/v3/binary/latest/25/ga/{os}/{arch}/jre/hotspot/normal/eclipse"
MARK_START, MARK_END = "<!-- JAVASPLUGIN_START -->", "<!-- JAVASPLUGIN_END -->"

TOOLS = [  # (lenh, lenh lay version, dung cho)
    ("git", ["git", "--version"], "bat buoc"),
    ("claude", ["claude", "--version"], "bat buoc"),
    ("node", ["node", "--version"], "bat buoc: codegraph, MySQL MCP (DBHub can Node >= 22.5)"),
    ("npm", ["npm", "--version"], "bat buoc: cai codegraph"),
    ("uv", ["uv", "--version"], "karellen-jdb-mcp + lenh jdtls"),
    ("java", ["java", "-version"], "JDK cho du an Java"),
    ("jdb", ["jdb", "-version"], "karellen-jdb-mcp (debug JVM dang chay)"),
    ("docker", ["docker", "--version"], "Maven MCP (maven-tools)"),
    ("mvn", ["mvn", "-v"], "build du an Maven"),
]
REQUIRED = ("git", "claude", "node", "npm")
HINTS = {  # cong cu -> lenh cai goi y theo nen tang
    "git": {"win": "winget install Git.Git", "mac": "brew install git", "linux": "sudo apt install git"},
    "claude": {"win": "irm https://claude.ai/install.ps1 | iex",
               "mac": "curl -fsSL https://claude.ai/install.sh | bash",
               "linux": "curl -fsSL https://claude.ai/install.sh | bash"},
    "node": {"win": "winget install OpenJS.NodeJS.LTS", "mac": "brew install node",
             "linux": "Node >= 22.5 qua nvm (nvm install --lts) hoac NodeSource"},
    "uv": {"win": "winget install astral-sh.uv", "mac": "brew install uv",
           "linux": "curl -LsSf https://astral.sh/uv/install.sh | sh"},
    "java": {"win": "winget install EclipseAdoptium.Temurin.21.JDK", "mac": "brew install openjdk@21",
             "linux": "sudo apt install openjdk-21-jdk"},
    "docker": {"win": "winget install Docker.DockerDesktop", "mac": "brew install --cask docker",
               "linux": "sudo apt install docker.io"},
    "mvn": {"win": "scoop install maven (hoac zip tu https://maven.apache.org/download.cgi)",
            "mac": "brew install maven", "linux": "sudo apt install maven"},
}
HINTS["npm"] = HINTS["node"]
HINTS["jdb"] = {k: v + ", roi them thu muc bin cua JDK vao PATH" for k, v in HINTS["java"].items()}

DRY = False
RESULTS = []  # (trang thai, muc, ghi chu)


# ---------- ham thuan (co test) ----------

def handoff_hooks(py):
    def hook(arg):
        return {"type": "command", "command": "%s -I ~/.claude/hooks/session_handoff.py %s" % (py, arg), "timeout": 10}
    return [("SessionStart", "session-start", {"matcher": "startup|resume|compact", "hooks": [hook("session-start")]}),
            ("Stop", "stop", {"hooks": [hook("stop")]}),
            ("PostCompact", "post-compact", {"hooks": [hook("post-compact")]})]


def merge_settings(settings, py):
    """Them 3 hook session_handoff + statusLine vao settings (sua tai cho). Tra ve danh sach thay doi."""
    changes = []
    hooks = settings.setdefault("hooks", {})
    for event, arg, group in handoff_hooks(py):
        groups = hooks.setdefault(event, [])
        mine = "session_handoff.py " + arg
        if not any(mine in (h.get("command") or "") for g in groups for h in g.get("hooks", [])):
            groups.append(group)
            changes.append("hook " + event)
    cur = settings.get("statusLine") or {}
    if "statusline.py" not in (cur.get("command") or ""):
        settings["statusLine"] = {"type": "command", "command": py + " -I ~/.claude/statusline.py"}
        changes.append("statusLine" + (" (thay %r)" % cur["command"] if cur.get("command") else ""))
    return changes


def _norm(s):
    return re.sub(r"[ \t]+\n", "\n", s.replace("\r\n", "\n")).strip()


def upsert_block(text, payload):
    """Chen/cap nhat payload vao CLAUDE.md giua 2 marker. Tra ve (noi dung moi, mo ta) hoac (None, ly do)."""
    block = "%s\n%s\n%s\n" % (MARK_START, payload.strip(), MARK_END)
    if text is None:
        return block, "tao moi"
    i, j = text.find(MARK_START), text.find(MARK_END)
    if i != -1 and j > i:
        new = text[:i] + block.rstrip("\n") + text[j + len(MARK_END):]
        return (None, "da co") if new == text else (new, "cap nhat khoi JAVASPLUGIN")
    if _norm(payload) in _norm(text):
        return None, "da co san (khong marker)"
    return text.rstrip("\n") + "\n\n" + block, "noi khoi JAVASPLUGIN vao cuoi"


# ---------- tien ich ----------

def plat():
    return "win" if IS_WIN else ("mac" if IS_MAC else "linux")


def report(status, item, note=""):
    if DRY and status == "DONE":
        status = "PLAN"
    RESULTS.append((status, item, note))
    print("  [%s] %s%s" % (status, item, (" - " + note) if note else ""))


def resolve(cmd):
    return [shutil.which(cmd[0]) or cmd[0]] + list(cmd[1:])


def run(cmd):
    """Chay lenh co ghi (in ra truoc, che mat khau). True neu thanh cong; dry-run: chi in."""
    shown = [re.sub(r"^(DSN=mysql://[^:@/]*:)[^@]*@", r"\1***@", a) for a in cmd]
    print("    $ " + " ".join(shown))
    if DRY:
        return True
    try:
        return subprocess.run(resolve(cmd)).returncode == 0
    except OSError as e:
        print("    ! %s" % e)
        return False


def output(cmd, ok_only=False):
    """Chay lenh chi-doc, tra ve stdout+stderr (chuoi rong neu khong chay duoc)."""
    try:
        p = subprocess.run(resolve(cmd), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if ok_only:
        return p.stdout if p.returncode == 0 else ""
    return (p.stdout or "") + (p.stderr or "")


def python_cmd():
    """Lenh python dung trong hook: 'python' (Windows) / 'python3', khong co thi duong dan tuyet doi."""
    name = "python" if IS_WIN else "python3"
    if shutil.which(name) and output([name, "--version"]).startswith("Python 3"):
        return name
    return '"%s"' % Path(sys.executable).as_posix()


def java_major(java):
    m = re.search(r'version "(\d+)(?:\.(\d+))?', output([java, "-version"]))
    if not m:
        return 0
    major = int(m.group(1))
    return int(m.group(2) or 0) if major == 1 else major


def data_dir():  # giu khop voi payload/jdtls-shim/jdtls_shim.py
    if IS_WIN:
        return Path(os.environ.get("LOCALAPPDATA") or HOME / "AppData" / "Local") / "javasplugin"
    return Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share") / "javasplugin"


def fetch(url, dest):
    """Tai archive (zip/tar.gz) va giai nen vao dest (bo thu muc goc duy nhat neu co)."""
    print("    v %s -> %s" % (url, dest))
    if DRY:
        return
    with tempfile.TemporaryDirectory() as tmp:
        arc = Path(tmp) / "download"
        req = urllib.request.Request(url, headers={"User-Agent": "javasplugin-installer"})
        with urllib.request.urlopen(req, timeout=120) as r, open(arc, "wb") as f:
            shutil.copyfileobj(r, f)
        out = Path(tmp) / "x"
        out.mkdir()
        if zipfile.is_zipfile(arc):
            with zipfile.ZipFile(arc) as z:
                z.extractall(out)  # zipfile tu bo duong dan tuyet doi va ".."
        else:
            with tarfile.open(arc) as t:
                if hasattr(tarfile, "data_filter"):
                    t.extractall(out, filter="data")
                else:
                    t.extractall(out, members=[m for m in t.getmembers()
                                               if not m.name.startswith(("/", "\\")) and ".." not in Path(m.name).parts])
        kids = list(out.iterdir())
        src = kids[0] if len(kids) == 1 and kids[0].is_dir() else out
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))


def user_mcp_servers():
    try:
        return json.loads(CLAUDE_JSON.read_text(encoding="utf-8")).get("mcpServers") or {}
    except (OSError, ValueError):
        return {}


# ---------- cac buoc ----------

def check_prereqs():
    print("== Kiem tra may: %s, Python %s ==" % (platform.platform(), platform.python_version()))
    missing = []
    for name, cmd, use in TOOLS:
        if shutil.which(name):
            first = (output(cmd).strip().splitlines() or [""])[0]
            print("  [OK]    %-6s %s" % (name, first))
        else:
            missing.append(name)
            print("  [THIEU] %-6s %s -> %s" % (name, use, HINTS[name][plat()]))
    m = re.match(r"v(\d+)\.(\d+)", output(["node", "--version"]).strip()) if shutil.which("node") else None
    if m and (int(m.group(1)), int(m.group(2))) < (22, 5):
        print("  [CANH BAO] Node %s.%s < 22.5: MySQL MCP (DBHub) se khong chay" % m.groups())
    print("  Lenh python cho hook: %s" % python_cmd())
    return [n for n in missing if n in REQUIRED]


def backup():
    targets = [CLAUDE_DIR / "settings.json", CLAUDE_DIR / "CLAUDE.md", CLAUDE_JSON] + [CLAUDE_DIR / f for f in FILES]
    existing = [p for p in targets if p.is_file()]
    if DRY or not existing:
        return
    dest = CLAUDE_DIR / "backups" / ("javasplugin-" + time.strftime("%Y%m%d-%H%M%S"))
    for p in existing:
        out = dest / p.relative_to(HOME)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
    report("OK", "backup", str(dest))


def step_files():
    for rel in FILES:
        src, dst = PAYLOAD / rel, CLAUDE_DIR / rel
        existed = dst.is_file()
        if existed and dst.read_bytes().replace(b"\r\n", b"\n") == src.read_bytes().replace(b"\r\n", b"\n"):
            report("OK", "~/.claude/" + rel)
            continue
        if not DRY:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        report("DONE", "~/.claude/" + rel, "ghi de (ban cu trong backup)" if existed else "")


def step_claude_md():
    path = CLAUDE_DIR / "CLAUDE.md"
    old = path.read_text(encoding="utf-8") if path.is_file() else None
    new, note = upsert_block(old, (PAYLOAD / "CLAUDE.md").read_text(encoding="utf-8"))
    if new is None:
        report("OK", "~/.claude/CLAUDE.md", note)
        return
    if not DRY:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8")
    report("DONE", "~/.claude/CLAUDE.md", note)


def step_settings():
    path = CLAUDE_DIR / "settings.json"
    settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    changes = merge_settings(settings, python_cmd())
    if not changes:
        report("OK", "~/.claude/settings.json (hook session_handoff + statusLine)")
        return
    if not DRY:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report("DONE", "~/.claude/settings.json", ", ".join(changes))


def step_plugins():
    have_mk = {m.get("name") for m in json.loads(output(["claude", "plugin", "marketplace", "list", "--json"], True) or "[]")}
    have = {p.get("id") for p in json.loads(output(["claude", "plugin", "list", "--json"], True) or "[]")
            if p.get("scope") == "user"}
    for name, repo in MARKETPLACES.items():
        if name in have_mk:
            report("OK", "marketplace " + name)
        else:
            report("DONE" if run(["claude", "plugin", "marketplace", "add", repo]) else "FAIL", "marketplace " + name, repo)
    for pid in PLUGINS:
        if pid in have:
            report("OK", "plugin " + pid)
        else:
            report("DONE" if run(["claude", "plugin", "install", pid, "--scope", "user"]) else "FAIL", "plugin " + pid)


def step_codegraph():
    if not shutil.which("codegraph"):
        if not run(["npm", "install", "-g", CODEGRAPH_NPM]):
            report("FAIL", "codegraph", "npm install -g " + CODEGRAPH_NPM)
            return
        if not DRY and not shutil.which("codegraph"):
            report("FAIL", "codegraph", "da cai nhung chua co tren PATH: mo terminal moi roi chay lai")
            return
    ok = run(["codegraph", "install", "--target=claude", "--location=global", "--yes"])
    report("DONE" if ok else "FAIL", "codegraph (MCP + quyen + prompt-hook + khoi CLAUDE.md)")


def step_jdb():
    if shutil.which("karellen-jdb-mcp"):
        report("OK", "lenh karellen-jdb-mcp")
    elif not shutil.which("uv"):
        report("SKIP", "lenh karellen-jdb-mcp", "can uv: " + HINTS["uv"][plat()])
    elif run(["uv", "tool", "install", JDB_MCP]):
        on_path = DRY or shutil.which("karellen-jdb-mcp")
        report("DONE", "lenh karellen-jdb-mcp", "" if on_path else "chua co tren PATH: chay 'uv tool update-shell' roi mo terminal moi")
    else:
        report("FAIL", "lenh karellen-jdb-mcp", "uv tool install " + JDB_MCP)
        return
    if IS_WIN and shutil.which("uv"):
        root = Path(output(["uv", "tool", "dir"], True).strip())
        files = list(root.glob("karellen-jdb-mcp/**/karellen_jdb_mcp/jdb_session.py"))
        text = files[0].read_text(encoding="utf-8") if files else ""
        if JDB_ATTACH_NEW in text:
            report("OK", "va karellen-jdb-mcp cho Windows (attach qua socket)")
        elif JDB_ATTACH_OLD in text:
            if not DRY:
                files[0].write_text(text.replace(JDB_ATTACH_OLD, JDB_ATTACH_NEW), encoding="utf-8")
            report("DONE", "va karellen-jdb-mcp cho Windows (attach qua socket)", str(files[0]))
        else:
            report("SKIP" if DRY and not files else "FAIL", "va karellen-jdb-mcp cho Windows",
                   "khong thay dong can va (khac ban 0.1.2?): jdb attach se loi tren Windows")
    if not shutil.which("jdb"):
        report("SKIP", "jdb tren PATH", "karellen-jdb-mcp can jdb: " + HINTS["jdb"][plat()])


def step_jdtls():
    if shutil.which("jdtls"):
        report("OK", "lenh jdtls")
        return
    if not shutil.which("uv"):
        report("SKIP", "lenh jdtls", "can uv: " + HINTS["uv"][plat()])
        return
    base = data_dir()
    if java_major("java") < 25 and not (base / "jre-25").is_dir():  # JDT.LS hien can Java 25
        arch = {"amd64": "x64", "x86_64": "x64", "arm64": "aarch64", "aarch64": "aarch64"}.get(platform.machine().lower(), "x64")
        fetch(JRE_URL.format(os={"win": "windows", "mac": "mac", "linux": "linux"}[plat()], arch=arch), base / "jre-25")
    if not (base / "jdtls" / "bin" / "jdtls").is_file():
        fetch(JDTLS_URL, base / "jdtls")
    ok = run(["uv", "tool", "install", "--force", str(PAYLOAD / "jdtls-shim")])
    report("DONE" if ok else "FAIL", "lenh jdtls (Eclipse JDT.LS + JRE 25 rieng)", str(base))


def step_mcp(args):
    servers = user_mcp_servers()
    if "maven-tools" in servers:
        report("OK", "MCP maven-tools")
    elif not shutil.which("docker"):
        report("SKIP", "MCP maven-tools", "can Docker: " + HINTS["docker"][plat()])
    else:
        if not run(["docker", "pull", MAVEN_IMAGE]):
            print("    ! docker pull loi (Docker chua chay?): MCP se tai image o lan dau dung")
        ok = run(["claude", "mcp", "add", "--scope", "user", "maven-tools", "--",
                  "docker", "run", "-i", "--rm", MAVEN_IMAGE])
        report("DONE" if ok else "FAIL", "MCP maven-tools", MAVEN_IMAGE)

    if not args.mysql_host:
        if "mysql" in servers:
            report("OK", "MCP mysql")
        else:
            report("SKIP", "MCP mysql", "chua co thong tin DB: chay lai voi --mysql-host ... (mat khau qua env MYSQL_PWD)")
        return
    # Cai san DBHub vao thu muc rieng: lan dau `npx` tai mat ~40s > timeout 30s cua MCP, bi giet giua chung
    # lam hong cache npx. Duong dan tu tinh (npm che chuoi giong UUID trong output cua no).
    prefix = data_dir() / "dbhub"
    pkg = prefix / "node_modules" / DBHUB_PKG / "package.json"
    entry = pkg.parent / "dist" / "index.js"
    have = pkg.is_file() and json.loads(pkg.read_text(encoding="utf-8")).get("version") == DBHUB_VER
    if not have and not run(["npm", "install", "--prefix", str(prefix), "%s@%s" % (DBHUB_PKG, DBHUB_VER)]):
        report("FAIL", "MCP mysql", "npm install %s@%s" % (DBHUB_PKG, DBHUB_VER))
        return
    if "mysql" in servers:
        run(["claude", "mcp", "remove", "mysql", "--scope", "user"])
    cmd = ["claude", "mcp", "add", "--scope", "user", "mysql"]
    # DSN thay cho DB_*: DBHub coi DB_PASSWORD rong la thieu cau hinh (XAMPP mac dinh root khong mat khau).
    pwd = os.environ.get("MYSQL_PWD", "")
    auth = quote(args.mysql_user, safe="") + (":" + quote(pwd, safe="") if pwd else "")
    cmd += ["-e", "DSN=mysql://%s@%s:%d/%s" % (auth, args.mysql_host, args.mysql_port, quote(args.mysql_db, safe=""))]
    cmd += ["--", "node", str(entry), "--transport", "stdio"]
    ok = run(cmd)
    report("DONE" if ok else "FAIL", "MCP mysql",
           "%s@%s:%d/%s" % (args.mysql_user, args.mysql_host, args.mysql_port, args.mysql_db))


def verify():
    """Kiem chung sau khi cai, khong phu thuoc shell. Tra ve so muc loi."""
    print("== Kiem chung ==")
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "SESSION_HANDOFF.md").write_text("# SESSION_HANDOFF\n## Next step\nverify-token-42\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        hook = subprocess.run([sys.executable, "-I", str(CLAUDE_DIR / "hooks" / "session_handoff.py"), "session-start"],
                              input=json.dumps({"cwd": d, "source": "startup"}), capture_output=True, text=True,
                              encoding="utf-8", env=env)
        report("OK" if "verify-token-42" in hook.stdout else "FAIL", "hook session-start in SESSION_HANDOFF.md", hook.stderr.strip()[-200:])
    line = subprocess.run([sys.executable, "-I", str(CLAUDE_DIR / "statusline.py")], input="{}", capture_output=True,
                          text=True, encoding="utf-8")
    report("OK" if line.returncode == 0 and line.stdout.strip() else "FAIL", "statusline in ra dong trang thai")
    have = {p.get("id") for p in json.loads(output(["claude", "plugin", "list", "--json"], True) or "[]")
            if p.get("scope") == "user" and p.get("enabled")}
    missing = [p for p in PLUGINS if p not in have]
    report("FAIL" if missing else "OK", "%d plugin user scope dang bat" % (len(PLUGINS) - len(missing)), ", ".join(missing))
    servers = user_mcp_servers()
    report("OK" if "codegraph" in servers else "FAIL", "MCP codegraph da dang ky")
    for name in ("mysql", "maven-tools"):
        report("OK" if name in servers else "SKIP", "MCP %s da dang ky" % name)
    for cmd in ("codegraph", "karellen-jdb-mcp", "jdtls", "jdb"):
        report("OK" if shutil.which(cmd) else ("FAIL" if cmd == "codegraph" else "SKIP"), "lenh %s tren PATH" % cmd)
    return sum(1 for r in RESULTS if r[0] == "FAIL")


def main(argv=None):
    global DRY
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)  # dung thu tu voi output lenh con
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description="Cai UNIX-JavaSPlugin agent kit vao ~/.claude")
    ap.add_argument("--check", action="store_true", help="chi kiem tra may, khong sua gi")
    ap.add_argument("--dry-run", action="store_true", help="in cac buoc se lam, khong sua gi")
    ap.add_argument("--verify", action="store_true", help="kiem chung ban cai hien tai (hook, statusline, plugin, MCP, lenh)")
    ap.add_argument("--mysql-host")
    ap.add_argument("--mysql-port", type=int, default=3306)
    ap.add_argument("--mysql-user")
    ap.add_argument("--mysql-db")
    args = ap.parse_args(argv)
    if args.mysql_host and not (args.mysql_user and args.mysql_db):
        ap.error("--mysql-host can kem --mysql-user va --mysql-db")

    if args.verify:
        return 1 if verify() else 0
    missing = check_prereqs()
    if args.check:
        return 0
    if missing:
        print("\nThieu cong cu bat buoc: %s. Cai xong (mo terminal moi) roi chay lai." % ", ".join(missing))
        return 2
    DRY = args.dry_run
    print("\n== %s %s ==" % ("DRY-RUN, se cai vao" if DRY else "Cai vao", CLAUDE_DIR))
    backup()
    steps = [step_files, step_claude_md, step_settings, step_plugins, step_codegraph, step_jdb, step_jdtls,
             lambda: step_mcp(args)]
    for step in steps:
        try:
            step()
        except Exception as e:  # mot buoc loi khong chan cac buoc sau
            report("FAIL", getattr(step, "__name__", "step"), repr(e))

    counts = {s: sum(1 for r in RESULTS if r[0] == s) for s in ("OK", "DONE", "PLAN", "SKIP", "FAIL")}
    print("\n== Tong ket: %s ==" % ", ".join("%d %s" % (n, s) for s, n in counts.items() if n))
    for status, item, note in RESULTS:
        if status in ("SKIP", "FAIL"):
            print("  [%s] %s - %s" % (status, item, note))
    if not DRY:
        print("Xong. Khoi dong lai Claude Code de nap plugin, hook va MCP moi.")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
