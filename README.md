# UNIX-JavaSPlugin-Agents

Bộ agent kit Claude Code cho dev Java server (Java + Maven + SQL/MySQL). Clone về máy mới, gõ
`/javasplugin-setup` là cài xong toàn bộ vào cấu hình Claude Code **cấp user** (mọi project đều dùng).
Chạy trên Windows, Linux, macOS.

## Bộ kit gồm gì

| Nhóm | Thành phần | Ghi chú |
|---|---|---|
| Hướng dẫn | `CLAUDE.md` global: Karpathy guidelines + mục 5 Session Handoff | chèn vào `~/.claude/CLAUDE.md`, không đè nội dung khác |
| Skill | `karpathy-guidelines` (bản sửa, có Session Handoff), `java-support` (decompile/deobfuscate Java) | `~/.claude/skills/` |
| Session handoff | hook `session_handoff.py` (SessionStart/Stop/PostCompact) + `statusline.py` | nhắc cập nhật `SESSION_HANDOFF.md` ở 75/85/95% context |
| Quy trình | **superpowers**: brainstorming, systematic-debugging, TDD, writing-plans… | obra/superpowers-marketplace |
| Code graph | **codegraph**: CLI + MCP + hook + khối CLAUDE.md | `npm i -g @colbymchenry/codegraph` |
| Java | **jvm-languages**, **backend-development** (agent java-pro, backend-architect…) | wshobson/agents |
| Java | **jdtls-lsp** + Eclipse JDT.LS + JRE 25 riêng | Java mặc định của máy không đổi |
| Java | **karellen-jdb-mcp**: debug JVM đang chạy (breakpoint, biến, thread) | cần `jdb` trên PATH |
| Maven | **maven-tools** MCP: version, CVE, license của dependency Maven Central | cần Docker |
| SQL | **database-design**, **database-migrations**, **database-cloud-optimization**, **developer-essentials** | wshobson/agents |
| MySQL | **DBHub** MCP: Claude đọc schema, chạy query trên DB thật | hỏi thông tin DB lúc setup |

## Cài trên máy mới

Cần có trước: git, [Claude Code](https://claude.com/claude-code), Python 3.8+
(Windows gọi `python`, Linux/macOS gọi `python3`). Repo private nên lúc clone git sẽ hỏi đăng nhập GitHub.

```
git clone https://github.com/HairModNRO/UNIX-JavaSPlugin-Agents
cd UNIX-JavaSPlugin-Agents
claude
```

Trong Claude Code gõ **`/javasplugin-setup`**. Claude sẽ kiểm tra máy, hỏi cài phần còn thiếu (Node.js,
uv, Docker, Maven, JDK), hỏi thông tin MySQL (để sau cũng được), cài, kiểm chứng rồi báo cáo.
Xong thì khởi động lại Claude Code.

## Chạy tay (không cần Claude)

```
python install.py --check      # chỉ kiểm tra máy
python install.py --dry-run    # xem các bước sẽ làm
python install.py              # cài; chạy lại bao nhiêu lần cũng được
```

Thêm MySQL MCP lúc nào cũng được. MySQL của XAMPP mặc định: `127.0.0.1:3306`, user `root`, **không mật khẩu**
(cứ để trống `MYSQL_PWD`), và phải bấm Start MySQL trong XAMPP Control Panel thì MCP mới kết nối được:

- `python install.py --mysql-host 127.0.0.1 --mysql-user root --mysql-db nro_account`

Có mật khẩu thì truyền qua biến môi trường, không qua cờ:

- Bash: `MYSQL_PWD='mat-khau' python3 install.py --mysql-host 127.0.0.1 --mysql-user root --mysql-db ten_db`
- PowerShell: `$env:MYSQL_PWD='mat-khau'; python install.py --mysql-host 127.0.0.1 --mysql-user root --mysql-db ten_db`

## Cập nhật

`git pull` rồi chạy lại `/javasplugin-setup` (hoặc `python install.py`).
Plugin lấy từ marketplace: `claude plugin update <tên-plugin>`.

## Sao lưu và gỡ

Mỗi lần cài, `settings.json`, `CLAUDE.md`, `~/.claude.json` và các file sắp bị ghi đè được copy vào
`~/.claude/backups/javasplugin-<giờ>/`. Muốn quay lại thì copy các file đó về chỗ cũ. Gỡ từng phần:

- plugin: `claude plugin uninstall <tên>`; MCP: `claude mcp remove <tên> -s user`
- lệnh jdtls: `uv tool uninstall javasplugin-jdtls`; karellen: `uv tool uninstall karellen-jdb-mcp`
- dữ liệu jdtls + JRE 25 + DBHub: xóa `%LOCALAPPDATA%\javasplugin` (Windows) hoặc `~/.local/share/javasplugin`

## Lưu ý

- **Mật khẩu MySQL** nằm dạng plaintext trong `~/.claude.json` (Claude Code lưu env của MCP như vậy).
  Đừng chia sẻ file đó.
- **jdtls-lsp trên Windows**: trình chạy LSP của Claude Code còn lỗi mở trên Windows. Lệnh `jdtls` của bộ
  kit là file `.exe` thật (Claude Code chặn `.cmd/.bat`) và đã được kiểm tra là trả lời LSP; nếu công cụ
  LSP vẫn báo không có server cho `.java` thì lỗi nằm phía Claude Code.
- Eclipse JDT.LS hiện cần **Java 25**, nên bộ cài tải một JRE 25 riêng (~50 MB) chỉ cho jdtls dùng.
- Windows báo **"Filename too long"** khi thêm marketplace: `git config --global core.longpaths true` rồi chạy lại.
- **karellen-jdb-mcp trên Windows**: bản gốc 0.1.2 attach qua shared memory nên luôn lỗi; bộ cài ghim bản
  0.1.2 và vá một dòng để attach qua socket. Đừng `uv tool upgrade karellen-jdb-mcp` trên Windows trừ khi
  bản mới đã sửa lỗi này (chạy lại `install.py` sau khi nâng cấp để vá lại nếu cần).
- `jdb` thường không có trên PATH (Oracle chỉ đưa java/javac vào `javapath`): thêm thư mục `bin` của JDK vào PATH.
- Không hỗ trợ `CLAUDE_CONFIG_DIR`: bộ cài luôn ghi vào `~/.claude`.

## Cấu trúc repo

```
.claude/skills/javasplugin-setup/SKILL.md   lệnh /javasplugin-setup
install.py                                  bộ cài, chỉ dùng thư viện chuẩn Python
payload/                                    file cài vào ~/.claude, cùng gói jdtls-shim
tests/test_install.py                       python -m unittest discover -s tests -v
docs/superpowers/                           spec và plan
```

**Bảo trì:** sửa skill/hook trên máy gốc xong thì copy vào `payload/` (riêng `CLAUDE.md` chỉ lấy phần trước
`<!-- CODEGRAPH_START -->`), chạy test, commit, push.

## Nguồn

- Karpathy guidelines: [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)
  (MIT), bản ở đây thêm mục 5 Session Handoff.
- Plugin và MCP bên thứ ba cài từ nguồn gốc, không chép vào repo: superpowers, wshobson/agents,
  anthropics/claude-plugins-official, karellen/claude-plugins, codegraph, DBHub, maven-tools-mcp,
  Eclipse JDT.LS, Eclipse Temurin.
