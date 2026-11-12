# JavaSPlugin agent kit — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> Ghi chú: theo CLAUDE.md của chủ repo ("state a brief plan: step → verify"), kế hoạch này giữ dạng ngắn; code nằm trong repo, không lặp lại ở đây. Thực thi inline trong phiên tạo ra nó.

**Goal:** Repo cài được toàn bộ agent kit vào Claude Code cấp user bằng `/javasplugin-setup` (hoặc `python install.py`).

**Architecture:** `install.py` (stdlib) làm các bước tất định và idempotent; skill dự án `/javasplugin-setup` điều phối phần cần người dùng (cài phần mềm hệ thống, thông tin MySQL, kiểm chứng). File riêng nằm trong `payload/`; plugin bên thứ ba cài từ marketplace gốc.

**Tech Stack:** Python 3.8+ stdlib, `unittest`, Claude Code CLI (`claude plugin …`, `claude mcp …`), npm, uv, Docker.

## Global Constraints

- Không phụ thuộc thư viện ngoài stdlib trong `install.py` và test.
- Chạy được trên Windows, Linux, macOS; lệnh hook: `python` (Windows) / `python3` (còn lại).
- Không đưa secret hay file cấu hình nguyên bản (`.credentials.json`, `~/.claude.json`, `settings.json`) vào repo.
- Mọi thay đổi cấu hình phải backup trước vào `~/.claude/backups/javasplugin-<YYYYmmdd-HHMMSS>/`; chạy lại không nhân đôi.
- Phiên bản ghim: DBHub `@bytebase/dbhub@1.6.1`, image `arvindand/maven-tools-mcp:3.2.4`, JRE Temurin 25 (cho jdtls).
- Commit kết thúc bằng các dòng attribution của phiên.

---

### Task 1: Khung repo + payload

**Files:** Create `.gitattributes`, `.gitignore`, `payload/CLAUDE.md`, `payload/statusline.py`, `payload/hooks/session_handoff.py`, `payload/skills/karpathy-guidelines/SKILL.md`, `payload/skills/java-support/SKILL.md`

- [ ] Copy file từ `~/.claude/` (CLAUDE.md: chỉ phần trước `<!-- CODEGRAPH_START -->`) → verify: `cmp` từng file với nguồn; `payload/CLAUDE.md` không chứa `CODEGRAPH`.
- [ ] `.gitattributes`: `* text=auto eol=lf` → verify: `git add --renormalize` không báo CRLF.
- [ ] Commit.

### Task 2: Hàm thuần của install.py (TDD)

**Files:** Create `tests/test_install.py`, `install.py`

**Interfaces (Produces):**
- `merge_settings(settings: dict, py: str) -> list[str]` — thêm 3 hook session_handoff + statusLine; trả danh sách thay đổi, `[]` nếu đã đủ.
- `upsert_block(text: str | None, payload: str) -> tuple[str | None, str]` — trả `(nội_dung_mới, mô_tả)` hoặc `(None, lý_do)` nếu không cần ghi.

- [ ] Viết test: thêm đủ 4 thay đổi rồi lần 2 trả `[]`; giữ key/hook khác; hook cũ dùng `python` khác vẫn được tính là đã có; statusLine lạ bị thay; CLAUDE.md: tạo mới có marker, idempotent, cập nhật khối giữ phần khác (kể cả khối CODEGRAPH), nội dung đã có không marker (kể cả CRLF) → bỏ qua, file lạ → nối khối cuối.
- [ ] Chạy `python -m unittest discover -s tests -v` → FAIL (chưa có hàm).
- [ ] Viết hàm tối thiểu → chạy lại → PASS.
- [ ] Commit.

### Task 3: Các bước cài + gói jdtls-shim

**Files:** Modify `install.py`; Create `payload/jdtls-shim/pyproject.toml`, `payload/jdtls-shim/jdtls_shim.py`

**Interfaces:** `main(argv) -> int` với cờ `--check`, `--dry-run`, `--mysql-host/--mysql-port/--mysql-user/--mysql-db` (mật khẩu: env `MYSQL_PWD`). Các bước: `check_prereqs`, `backup`, `step_files`, `step_claude_md`, `step_settings`, `step_plugins`, `step_codegraph`, `step_jdb`, `step_jdtls`, `step_mcp`, in tổng kết (OK / DONE / SKIP / FAIL), exit 1 nếu có FAIL, exit 2 nếu thiếu công cụ bắt buộc (git, claude, node, npm).

- [ ] Viết các bước → verify: `python install.py --check` và `--dry-run` trên máy thật (chỉ đọc) in đúng kế hoạch; unittest vẫn PASS.
- [ ] Shim `jdtls`: đặt `JAVA_HOME` = JRE 25 riêng (nếu có) rồi chạy `<data>/jdtls/bin/jdtls` → verify ở Task 4.
- [ ] Commit.

### Task 4: Chạy thật trong HOME giả

- [ ] Ghi checksum `~/.claude/settings.json`, `~/.claude.json`, `~/.claude/CLAUDE.md` thật.
- [ ] Đặt `USERPROFILE/HOME/APPDATA/LOCALAPPDATA` (+ `UV_TOOL_DIR/UV_TOOL_BIN_DIR`) vào thư mục sandbox → `install.py --check`, `--dry-run`, cài với MySQL giả → verify: tổng kết không FAIL (trừ mục thiếu Docker = SKIP); `claude plugin list --json` (sandbox) có 9 plugin; `~/.claude.json` sandbox có `codegraph`, `mysql`.
- [ ] Cài lần 2 → verify: mọi mục OK/SKIP, settings.json/CLAUDE.md sandbox không đổi (so hash).
- [ ] Smoke: hook session-start in nội dung SESSION_HANDOFF.md mẫu; statusline in dòng trạng thái; `jdtls` (shim, JRE 25) trả lời LSP `initialize`.
- [ ] Verify checksum cấu hình thật không đổi.

### Task 5: Skill `/javasplugin-setup` + README

**Files:** Create `.claude/skills/javasplugin-setup/SKILL.md`, `README.md`

- [ ] Skill: check → cài phần thiếu (hỏi 1 lần) → hỏi MySQL → `install.py` → kiểm chứng → báo cáo + nhắc khởi động lại. `disable-model-invocation: true`.
- [ ] README tiếng Việt: thành phần, cài máy mới, chạy tay, MySQL sau, cập nhật, backup/gỡ, lưu ý, nguồn.
- [ ] Verify: `claude plugin validate .claude/skills` (hoặc kiểm frontmatter), mở `claude` trong repo thấy `/javasplugin-setup`.
- [ ] Commit.

### Task 6: Quét secret + push

- [ ] Quét repo: token/khóa/mật khẩu/đường dẫn cá nhân → verify: không có kết quả thật.
- [ ] `git push -u origin main` → verify: `git ls-remote origin` có `refs/heads/main` khớp HEAD.
