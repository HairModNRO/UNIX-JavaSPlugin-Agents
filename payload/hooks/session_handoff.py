"""Hook SESSION_HANDOFF cho Claude Code.

Goi:   python -I ~/.claude/hooks/session_handoff.py <session-start|stop|post-compact>
Input: JSON cua hook tren stdin.
File:  <project>/SESSION_HANDOFF.md, <project> = $CLAUDE_PROJECT_DIR neu co, nguoc lai "cwd" trong stdin.

  session-start  in noi dung file ra stdout -> Claude Code dua vao context (startup/resume/compact).
  stop           doc % context tu ~/.claude/statusline-input.json (statusline.py ghi); vuot moc
                 NUDGE_BANDS chua nhac trong phien -> tra {"decision":"block"} de Claude cap nhat file.
  post-compact   luu compact_summary vao section auto-snapshot (thay the, khong noi them).
"""
import json, re
import os
import sys
import time

HOME = os.path.expanduser("~")
STATUS = os.path.join(HOME, ".claude", "statusline-input.json")
NUDGE_BANDS = (75, 85, 95)
INJECT_MAX = 9000      # >10000 ky tu thi Claude Code day output ra file rieng
SNAPSHOT_MAX = 6000
START = "<!-- auto-snapshot:start -->"
END = "<!-- auto-snapshot:end -->"
TEMPLATE = """# SESSION_HANDOFF — {name}
Updated: {now}
## Goal

## Done (newest first)

## Next step (exact, actionable)

## Blockers / open questions

## Gotchas
"""


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def handoff_path(data):
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    return os.path.join(root, "SESSION_HANDOFF.md")


def session_start(data):
    path = handoff_path(data)
    if not os.path.isfile(path):
        return
    text = read_text(path)
    note = ""
    if len(text) > INJECT_MAX:
        text = text[:INJECT_MAX]
        note = "\n[... truncated at %d chars - read the file for the rest]" % INJECT_MAX
    print("[SESSION_HANDOFF] injected by hook (source=%s) - %s" % (data.get("source"), path))
    print("Read this before doing anything else. Continue from 'Next step'; do not redo items under 'Done'. "
          "Update the file after each completed task.")
    print("--- SESSION_HANDOFF.md ---")
    print(text + note)
    print("--- end SESSION_HANDOFF.md ---")


def stop(data):
    if data.get("stop_hook_active"):
        return
    status = load_json(STATUS)
    if not status or status.get("session_id") != data.get("session_id"):
        return  # phien khac vua ghi de, khong biet % cua phien nay
    pct = (status.get("context_window") or {}).get("used_percentage")
    if pct is None:
        return
    bands = NUDGE_BANDS
    override = os.environ.get("SESSION_HANDOFF_BANDS")  # chi de test
    if override:
        bands = tuple(int(x) for x in override.split(","))
    due = [b for b in bands if pct >= b]
    if not due:
        return
    band = max(due)
    state_dir = data.get("scratchpad_dir")
    if state_dir:
        state_path = os.path.join(state_dir, "session_handoff_nudge.json")
    else:
        state_path = os.path.join(HOME, ".claude", "session_handoff_nudge_%s.json" % data.get("session_id"))
    state = load_json(state_path) or {}
    if state.get("band", 0) >= band:
        return  # moc nay da nhac trong phien
    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump({"band": band, "pct": pct, "t": time.time()}, f)
    path = handoff_path(data)
    if os.path.isfile(path) and time.time() - os.path.getmtime(path) < 300:
        return  # vua cap nhat trong 5 phut, khong can nhac
    print(json.dumps({
        "decision": "block",
        "reason": "[SESSION_HANDOFF] Context at %s%%. Update %s now: what you just did, the exact next step, "
                  "blockers. Then finish your turn." % (pct, path),
    }))


def post_compact(data):
    summary = (data.get("compact_summary") or "").strip()
    m = re.search(r"<summary>(.*?)(?:</summary>|$)", summary, re.S)
    if m:
        summary = m.group(1).strip()  # bo khoi <analysis>, chi giu tom tat that
    if not summary:
        return
    path = handoff_path(data)
    root = os.path.dirname(path)
    is_project = os.path.isdir(os.path.join(root, ".claude")) or os.path.isdir(os.path.join(root, ".git"))
    if not (os.path.isfile(path) or is_project):
        return  # khong rai file vao thu muc khong phai project
    now = time.strftime("%Y-%m-%d %H:%M")
    if os.path.isfile(path):
        text = read_text(path)
    else:
        text = TEMPLATE.format(name=os.path.basename(root) or root, now=now)
    if len(summary) > SNAPSHOT_MAX:
        summary = summary[:SNAPSHOT_MAX] + "\n[... truncated]"
    block = "%s\n## Auto-snapshot (compaction %s, trigger=%s)\n%s\n%s\n" % (START, now, data.get("trigger"), summary, END)
    i, j = text.find(START), text.find(END)
    if i != -1 and j > i:
        text = text[:i] + block + text[j + len(END):].lstrip("\n")
    else:
        text = text.rstrip("\n") + "\n\n" + block
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    raw = sys.stdin.read()
    try:
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    handler = {"session-start": session_start, "stop": stop, "post-compact": post_compact}.get(event)
    if handler:
        handler(data)


if __name__ == "__main__":
    main()
