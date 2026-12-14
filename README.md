# PhoneDeck: biến iPhone thành Stream Deck cho Mac

## Cài nhanh (khuyên dùng, có tự cập nhật)
Mở Terminal trên Mac và chạy:
```bash
curl -fsSL https://raw.githubusercontent.com/HvThang02/phonedeck/main/setup.sh | bash
```
PhoneDeck sẽ tự kiểm tra GitHub mỗi 5 phút, có bản mới thì tự tải về và khởi động lại. iPhone cũng tự làm mới giao diện. Muốn cập nhật ngay thì bấm nút **Cập nhật** trong trang Chung.

Lưu ý: nếu bạn tự sửa `buttons.json` trên Mac, khi có bản mới thì bản sửa đó được lưu thành `buttons.backup-<ngày>.json`.

## Cài đặt thủ công (từ file zip)
1. Chép thư mục `phonedeck` vào Mac, ví dụ đặt ở `~/phonedeck`.
2. Mở **Terminal** và chạy:
   ```bash
   cd ~/phonedeck
   ./install.sh
   ```
   Nếu máy báo thiếu Python, chạy `xcode-select --install`, đợi cài xong rồi chạy lại `./install.sh`.
3. Terminal sẽ in ra một địa chỉ, ví dụ `http://192.168.1.25:8765/?t=AbC123...`.
4. **Cấp quyền**: vào System Settings → Privacy & Security → **Accessibility**, bấm **+** và thêm file python3 mà install.sh in ra (đây là quyền cho các nút gửi phím tắt). Lần đầu bấm các nút Media hoặc Dark mode, macOS sẽ hỏi quyền "Automation", bạn chọn **Allow**.

## Trên iPhone
1. iPhone phải dùng **cùng Wi-Fi** với Mac.
2. Mở **Safari** và gõ đúng địa chỉ ở bước 3, có cả đoạn `?t=...`.
3. Bấm nút **Chia sẻ** → **Thêm vào MH chính** (Add to Home Screen).
4. Từ giờ chỉ cần mở icon PhoneDeck trên màn hình chính. App chạy toàn màn hình, vuốt trái/phải để đổi trang.

Mẹo: bật **Guided Access** (Cài đặt → Trợ năng) và tắt tự khoá màn hình để iPhone làm deck cố định trên bàn.

## Sửa / thêm nút
Mở `buttons.json` bằng bất kỳ trình soạn thảo nào. Lưu xong thì iPhone tự cập nhật, không cần khởi động lại.

```json
{ "label": "Tên nút", "icon": "🚀", "color": "#0a84ff", "type": "app", "value": "Google Chrome" }
```

| type | value là | Ví dụ |
|---|---|---|
| `app` | Tên ứng dụng | `"Spotify"` |
| `url` | Link | `"https://youtube.com"` |
| `keys` | Tổ hợp phím | `"cmd+shift+4"`, `"ctrl+cmd+q"`, `"cmd+space"` |
| `shell` | Lệnh terminal | `"open ~/Downloads"` |
| `applescript` | Mã AppleScript | `"set volume output volume 50"` |
| `shortcut` | Tên Phím tắt (app Shortcuts) | `"Bật chế độ làm việc"` |

Phím hỗ trợ: `cmd`, `shift`, `opt`, `ctrl`, cùng chữ/số và `space`, `return`, `tab`, `esc`, `delete`, `left/right/up/down`, `f1`–`f12`.
Thêm `"app": "Figma"` vào một trang (hoặc vào từng nút) để app đó được đưa lên trước rồi mới gửi phím. Nhờ vậy, đang ở app khác mà bấm nút Figma thì phím vẫn đến đúng Figma. Nếu dùng Cursor thay cho VS Code, đổi `"Visual Studio Code"` thành `"Cursor"`.

Icon có sẵn: code, terminal, command, search, file-search, comment, align, pencil, arrow-left/right, chevron-left/right, sidebar, columns, save, x, undo, redo, rotate-cw, refresh, globe, bug, server, git, eraser, figma, pointer, frame, square, circle, pen, type, rows, group, ungroup, component, layers, maximize, zoom-in, zoom-out, eye-off, download, copy, clipboard, crop, grid, lock, moon, play, phone, phone-off.

Muốn thêm trang thì thêm một object `{ "name": "...", "buttons": [...] }` vào `pages`. `columns` là số cột khi cầm dọc.

## Nút Zalo
Hai nút "Bắt máy Zalo" và "Từ chối / Cúp" tìm nút trả lời hoặc từ chối trong cửa sổ cuộc gọi của Zalo rồi bấm vào. Zalo không có phím tắt chính thức cho việc này. Nếu bấm mà báo "Không thấy cuộc gọi", hãy gửi tên chính xác của nút trên màn hình cuộc gọi để sửa lại.

## Gỡ cài đặt
```bash
./uninstall.sh
```

## Lỗi thường gặp
- **iPhone báo không kết nối được**: kiểm tra cùng Wi-Fi, và nếu Mac bật Firewall thì cho phép python3 nhận kết nối.
- **Nút phím tắt không chạy**: chưa cấp quyền Accessibility (bước 4).
- **IP của Mac thay đổi**: đặt IP tĩnh cho Mac trong router, hoặc dùng `http://TenMac.local:8765/?t=...`.
- **Xem log**: `phonedeck.log` trong thư mục này.
- **Muốn đổi mã truy cập**: xoá `settings.json` rồi chạy lại `./install.sh`, sau đó thêm lại app trên iPhone.

Bảo mật: chỉ người có đúng mã `?t=...` mới điều khiển được Mac. Đừng chia sẻ link này.
