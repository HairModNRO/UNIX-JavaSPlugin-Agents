"""Statusline Claude Code:  🧠 context da dung % | ⏰ 5 gio da dung % | 📅 tuan da dung % | 🤖 quota anh Codex da dung %

Nguon so lieu (da kiem 2026-10-31):
  - Claude: JSON tren stdin (context_window.used_percentage, rate_limits.five_hour / seven_day.used_percentage).
    Ban ghi stdin moi nhat luu o ~/.claude/statusline-input.json de kiem truong.
  - Codex anh: Codex KHONG luu % quota anh. Server chi bao khi het (HTTP 429, limit_window_minutes=1440).
    Dung luong do duoc: 271 anh / 24 gio (dem ~/.codex/generated_images truoc luc bi chan 2026-10-31 00:37).
    Da dung = so anh trong cua so 24 gio hien tai, neo theo moc reset da biet. Chinh o statusline-codex.json.
"""
import json
import os
import sys
import time

HOME = os.path.expanduser("~")
CFG = os.path.join(HOME, ".claude", "statusline-codex.json")
CACHE = os.path.join(HOME, ".claude", "statusline-codex-cache.json")
GEN = os.path.join(HOME, ".codex", "generated_images")

R, Y, G, D, X = "\033[31m", "\033[33m", "\033[32m", "\033[90m", "\033[0m"


def color_used(v):
    return R if v > 80 else (Y if v > 50 else G)


def get(d, *path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def codex_left():
    cfg = {"quota": 271, "anchor": 1793427673, "window_min": 1440}
    try:
        cfg.update(json.load(open(CFG, encoding="utf-8")))
    except Exception:
        pass
    now = time.time()
    win = cfg["window_min"] * 60
    k = (now - cfg["anchor"]) // win
    start = cfg["anchor"] + k * win
    end = start + win
    # cache 30 giay: dem file anh khong can moi lan ve
    try:
        c = json.load(open(CACHE, encoding="utf-8"))
        if c.get("start") == start and now - c.get("t", 0) < 30:
            return c["used"], cfg["quota"], end
    except Exception:
        pass
    used = 0
    if os.path.isdir(GEN):
        for dp, _, fn in os.walk(GEN):
            for f in fn:
                try:
                    if os.path.getmtime(os.path.join(dp, f)) >= start:
                        used += 1
                except OSError:
                    pass
    try:
        json.dump({"start": start, "used": used, "t": now}, open(CACHE, "w", encoding="utf-8"))
    except Exception:
        pass
    return used, cfg["quota"], end


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}
    try:
        open(os.path.join(HOME, ".claude", "statusline-input.json"), "w", encoding="utf-8").write(raw)
    except Exception:
        pass

    parts = []
    ctx = get(data, "context_window", "used_percentage")
    if ctx is None:
        parts.append("🧠 " + D + "?" + X)
    else:
        parts.append("🧠 " + (R if ctx > 80 else (Y if ctx > 50 else G)) + "%d%%" % round(ctx) + X)

    for icon, key in (("⏰", "five_hour"), ("📅", "seven_day")):
        used = get(data, "rate_limits", key, "used_percentage")
        if used is None:
            parts.append(icon + " " + D + "?" + X)
        else:
            parts.append(icon + " " + color_used(used) + "%d%%" % round(used) + X)

    try:
        used, quota, end = codex_left()
        pct = min(100.0, 100.0 * used / quota)
        s = "🤖 " + color_used(pct) + "%d%%" % round(pct) + X
        if pct >= 100:
            s += D + " →" + time.strftime("%H:%M", time.localtime(end)) + X
        parts.append(s)
    except Exception:
        parts.append("🤖 " + D + "?" + X)

    print(" │ ".join(parts), end="")


if __name__ == "__main__":
    main()
