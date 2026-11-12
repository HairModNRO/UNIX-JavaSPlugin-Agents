"""Test phần gộp cấu hình của install.py: python -m unittest discover -s tests -v"""
import importlib.util
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location("install", Path(__file__).resolve().parents[1] / "install.py")
install = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(install)

PY = "python3"


def commands(settings, event):
    return [h["command"] for g in settings["hooks"].get(event, []) for h in g["hooks"]]


class MergeSettingsTest(unittest.TestCase):
    def test_adds_hooks_and_statusline_then_is_idempotent(self):
        s = {"model": "opus",
             "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "codegraph prompt-hook"}]}]}}
        self.assertEqual(len(install.merge_settings(s, PY)), 4)
        self.assertEqual(install.merge_settings(s, PY), [])
        self.assertEqual(s["model"], "opus")
        self.assertEqual(commands(s, "UserPromptSubmit"), ["codegraph prompt-hook"])
        self.assertEqual(s["hooks"]["SessionStart"][0]["matcher"], "startup|resume|compact")
        self.assertEqual(commands(s, "SessionStart"), ["python3 -I ~/.claude/hooks/session_handoff.py session-start"])
        self.assertEqual(commands(s, "Stop"), ["python3 -I ~/.claude/hooks/session_handoff.py stop"])
        self.assertEqual(commands(s, "PostCompact"), ["python3 -I ~/.claude/hooks/session_handoff.py post-compact"])
        self.assertEqual(s["statusLine"], {"type": "command", "command": "python3 -I ~/.claude/statusline.py"})

    def test_existing_handoff_hook_with_other_python_is_kept(self):
        s = {"hooks": {"Stop": [{"hooks": [{"type": "command",
                                             "command": "python -I ~/.claude/hooks/session_handoff.py stop"}]}]}}
        install.merge_settings(s, PY)
        self.assertEqual(commands(s, "Stop"), ["python -I ~/.claude/hooks/session_handoff.py stop"])

    def test_foreign_statusline_is_replaced_and_reported(self):
        s = {"statusLine": {"type": "command", "command": "bash ~/.claude/statusline-command.sh"}}
        changes = install.merge_settings(s, PY)
        self.assertEqual(s["statusLine"]["command"], "python3 -I ~/.claude/statusline.py")
        self.assertTrue(any("statusline-command.sh" in c for c in changes))


class UpsertBlockTest(unittest.TestCase):
    PAYLOAD = "# Guidelines\n\n## 5. Session Handoff\nKeep it current.\n"

    def test_new_file_gets_fenced_block(self):
        text, _ = install.upsert_block(None, self.PAYLOAD)
        self.assertTrue(text.startswith(install.MARK_START + "\n# Guidelines"))
        self.assertTrue(text.rstrip().endswith(install.MARK_END))

    def test_second_run_changes_nothing(self):
        text, _ = install.upsert_block(None, self.PAYLOAD)
        self.assertIsNone(install.upsert_block(text, self.PAYLOAD)[0])

    def test_block_is_updated_and_surroundings_kept(self):
        codegraph = "<!-- CODEGRAPH_START -->\n## CodeGraph\n<!-- CODEGRAPH_END -->\n"
        old = "intro\n\n" + install.upsert_block(None, "old rules\n")[0] + "\n" + codegraph
        new, _ = install.upsert_block(old, self.PAYLOAD)
        self.assertTrue(new.startswith("intro\n\n" + install.MARK_START))
        self.assertIn("## 5. Session Handoff", new)
        self.assertNotIn("old rules", new)
        self.assertTrue(new.endswith(codegraph))

    def test_unfenced_copy_is_detected_even_with_crlf(self):
        text = self.PAYLOAD.replace("\n", "\r\n") + "\r\n<!-- CODEGRAPH_START -->\r\nx\r\n<!-- CODEGRAPH_END -->\r\n"
        self.assertIsNone(install.upsert_block(text, self.PAYLOAD)[0])

    def test_foreign_file_gets_block_appended(self):
        new, _ = install.upsert_block("my own rules\n", self.PAYLOAD)
        self.assertTrue(new.startswith("my own rules\n\n" + install.MARK_START))


if __name__ == "__main__":
    unittest.main()
