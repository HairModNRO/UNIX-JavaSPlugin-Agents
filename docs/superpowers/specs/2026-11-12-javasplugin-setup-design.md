# Thiết kế: UNIX-JavaSPlugin-Agents + `/javasplugin-setup`

Ngày: 2026-11-12 · Trạng thái: đã duyệt (cách A)

## Mục tiêu

Một repo private chứa bộ agent kit cho dev Java server (game server Java + MySQL). Trên máy mới:
`git clone` → `cd UNIX-JavaSPlugin-Agents` → `claude` → `/javasplugin-setup` là cài xong toàn bộ vào
cấu hình Claude Code **cấp user** (dùng cho mọi project). Chạy được trên Windows, Linux, macOS.

## Thành phần

| Nhóm | Mục | Nguồn |
|---|---|---|
| Hướng dẫn | CLAUDE.md global (Karpathy 1–4 + Session Handoff 5) | vendored (`payload/CLAUDE.md`) |
| Skill riêng | karpathy-guidelines (bản sửa: thêm mục 5), java-support | vendored (`payload/skills/`) |
| Session handoff | `session_handoff.py` (SessionStart/Stop/PostCompact) + `statusline.py` | vendored |
| Quy trình | superpowers (brainstorming, systematic-debugging, TDD, plans…) | `obra/superpowers-marketplace` |
| Code graph | codegraph CLI + MCP + hook `prompt-hook` + khối CLAUDE.md | npm `@colbymchenry/codegraph` + `codegraph install` |
| Java | jvm-languages, backend-development | `wshobson/agents` |
| Java | jdtls-lsp (+ Eclipse JDT.LS + JRE 25 riêng + lệnh `jdtls`) | `anthropics/claude-plugins-official` |
| Java | karellen-jdb-mcp (debug JVM đang chạy) | `karellen/claude-plugins` + `uv tool install` |
| Maven | maven-tools MCP (Maven Central: version, CVE, license) | Docker `arvindand/maven-tools-mcp:3.2.4` |
| SQL | database-design, database-migrations, database-cloud-optimization, developer-essentials | `wshobson/agents` |
| MySQL | DBHub MCP (đọc schema, chạy query) | npm `@bytebase/dbhub@1.6.1` |

Plugin của bên thứ ba **không** copy vào repo: setup cài từ marketplace gốc (bản mới nhất, repo nhỏ,
đúng license). Chỉ file riêng của chủ repo được vendored.

## Kiến trúc

```
.claude/skills/javasplugin-setup/SKILL.md  ← lệnh /javasplugin-setup (Claude điều phối)
install.py                                 ← bộ cài tất định, chỉ dùng stdlib Python 3.8+
payload/                                   ← file được cài vào ~/.claude
payload/jdtls-shim/                        ← gói Python nhỏ, `uv tool install` → lệnh `jdtls(.exe)`
tests/test_install.py                      ← unittest cho phần gộp settings/CLAUDE.md
```

- `install.py --check`: chỉ kiểm tra máy, không sửa gì. `--dry-run`: in các bước. Không cờ: cài.
- Chạy lại bao nhiêu lần cũng được (idempotent): mục nào đã có thì bỏ qua.
- Trước khi sửa, sao lưu `settings.json`, `CLAUDE.md`, `~/.claude.json` và file sắp bị ghi đè vào
  `~/.claude/backups/javasplugin-<YYYYmmdd-HHMMSS>/`.
- Skill lo phần cần con người: cài phần mềm hệ thống (winget/brew/apt — hỏi một lần), hỏi thông tin
  MySQL, đọc lỗi rồi chạy lại, kiểm chứng và báo cáo.

## Quy tắc ghi cấu hình

- `settings.json`: thêm 3 hook `session_handoff.py` (SessionStart matcher `startup|resume|compact`,
  Stop, PostCompact, timeout 10) và `statusLine` → `statusline.py`. Hook nào đã có (so theo
  `session_handoff.py <event>`) thì giữ nguyên. statusLine khác thì thay (bản cũ nằm trong backup).
  Lệnh Python: `python` trên Windows, `python3` nơi khác; không có thì dùng đường dẫn tuyệt đối.
- `CLAUDE.md`: chưa có → tạo; có khối `<!-- JAVASPLUGIN_START/END -->` → thay khối; nội dung đã có sẵn
  (không marker) → bỏ qua; còn lại → nối khối vào cuối. Khối CodeGraph do `codegraph install` tự ghi.
- Plugin: `claude plugin marketplace add` / `claude plugin install --scope user`; đã có thì bỏ qua
  (so với `--json` của `list`).
- MCP: `claude mcp add --scope user`; kiểm tra tồn tại bằng cách đọc `~/.claude.json` (không gọi
  `claude mcp get` vì lệnh đó khởi động server).
- DBHub cài sẵn bằng `npm install --prefix <data>/dbhub` và chạy `node <data>/dbhub/.../dist/index.js`
  (không dùng `npx`: lần đầu tải ~40s > timeout 30s của MCP, bị giết giữa chừng làm hỏng cache npx).
- MySQL: chỉ đăng ký khi có `--mysql-host`; mật khẩu lấy từ env `MYSQL_PWD` (không qua cờ). Thông tin
  truyền cho DBHub qua env `DB_TYPE/DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME`. Có rồi thì thay.

## Dữ kiện đã kiểm chứng (2026-11-12)

- `codegraph install --target=claude --location=global --yes` ghi MCP (`~/.claude.json`), quyền
  `mcp__codegraph__*`, hook UserPromptSubmit `codegraph prompt-hook`, khối `<!-- CODEGRAPH_START/END -->`
  trong `~/.claude/CLAUDE.md`. Nó dùng `os.homedir()`.
- Hook Stop của session_handoff đọc `~/.claude/statusline-input.json` do `statusline.py` ghi → bắt
  buộc cài kèm statusline.
- JDT.LS 1.64 (snapshot) cần **Java 25**: bundle `org.eclipse.core.filesystem` đòi `osgi.ee JavaSE 25`
  (chạy thử trên Java 21: không lên). Launcher `bin/jdtls.py` chỉ kiểm tra ≥ 21 nên không báo lỗi.
  → setup tải Temurin **JRE 25** riêng (`api.adoptium.net/v3/binary/latest/25/ga/<os>/<arch>/jre/...`)
  vào thư mục dữ liệu user, chỉ jdtls dùng; Java mặc định không đổi. Bỏ qua nếu `java` trên PATH ≥ 25.
- Claude Code trên Windows từ chối chạy LSP qua `.cmd/.bat` → lệnh `jdtls` là launcher `.exe` do
  `uv tool install payload/jdtls-shim` tạo. Thư mục dữ liệu: `%LOCALAPPDATA%\javasplugin` (Windows),
  `${XDG_DATA_HOME:-~/.local/share}/javasplugin` (Linux/macOS).
- karellen-jdb-mcp (plugin) chạy lệnh `karellen-jdb-mcp` → cần `uv tool install karellen-jdb-mcp`
  (Python ≥ 3.11) và `jdb` trên PATH (Oracle `javapath` không có `jdb`).
- karellen-jdb-mcp 0.1.2 chạy `jdb -attach host:port`; trên Windows `-attach` dùng shared memory nên luôn lỗi
  (`shmemBase_attach failed`). Bộ cài ghim 0.1.2 và (chỉ trên Windows) vá đúng dòng đó thành
  `-connect com.sun.jdi.SocketAttach:hostname=..,port=..`; không thấy dòng → báo FAIL, không vá mù.
- npm che chuỗi giống UUID trong output (`npm root -g` có thể trả đường dẫn chứa `***`) → không đọc
  đường dẫn từ output của npm.
- DBHub 1.6.1 cần Node ≥ 22.5. maven-tools cần Docker (tải image trước để MCP khởi động nhanh).

## Ngoài phạm vi

Gỡ cài tự động (đã có backup), hỗ trợ `CLAUDE_CONFIG_DIR`, tự cài phần mềm hệ thống trong
`install.py` (skill làm, có hỏi), nhiều DB MySQL cùng lúc.

## Kiểm thử

1. `python -m unittest discover -s tests -v`: gộp settings/CLAUDE.md, chạy 2 lần không trùng.
2. Chạy thật trong HOME giả (đổi `USERPROFILE/HOME/APPDATA/LOCALAPPDATA`): `--check`, `--dry-run`,
   cài, cài lần 2 (không thay đổi gì), kiểm tra cấu hình thật của máy không bị đụng (so checksum).
3. Smoke test: hook session-start in nội dung SESSION_HANDOFF.md; statusline in ra dòng trạng thái;
   jdtls trả lời LSP `initialize` khi chạy bằng JRE 25.
