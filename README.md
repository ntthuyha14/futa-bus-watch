# FutaBusWatch

Kiểm tra futabus.vn định kỳ, có chuyến trả về thì hiện thông báo Windows + chuông và mở trang đặt vé.

## Cài trên máy khác (Windows 10/11)
1. Cài Python 3 (https://www.python.org/downloads/), nhớ tick **Add python.exe to PATH**.
2. Copy cả thư mục `FutaBusWatch` sang máy đó (USB, Drive, Zalo...). Không cần copy `state.json`, `futa_watch.log`.
3. Chuột phải `setup.ps1` → **Run with PowerShell** (hoặc `powershell -ExecutionPolicy Bypass -File setup.ps1`).
4. Thấy thông báo "FUTA: TEST" là xong. Muốn đổi chu kỳ: `setup.ps1 -Minutes 10`.

## Đổi tuyến / ngày
Sửa `config.json`: mỗi tuyến là 1 mục `name` + `url`. Lấy `url` bằng cách tìm vé trên futabus.vn rồi copy link trên thanh địa chỉ.
- `min_empty_seats`: 0 = có chuyến là báo; 1 = chỉ báo chuyến còn ghế.
- `open_browser_on_found`: tự mở trang đặt vé khi có vé.
- `ntfy_topic`: tên kênh ntfy để báo về điện thoại (app "ntfy", Subscribe đúng tên này). Để `""` nếu không dùng.

## Gỡ
`Unregister-ScheduledTask -TaskName FutaBusWatch -Confirm:$false` rồi xóa thư mục.

## Lưu ý
- Máy phải bật, không sleep, và đang đăng nhập Windows (để hiện thông báo).
- Chỉ chạy trên Windows.
- Không nên để 2 máy cùng chạy nếu không cần, tránh gọi trang quá dày.

## Chạy trên cloud (GitHub Actions)
Repo: https://github.com/ntthuyha14/futa-bus-watch — workflow `futa-watch` chạy mỗi ~5 phút (GitHub hay trễ 5–15 phút), không cần bật laptop.
- Tên kênh ntfy nằm trong Secret `NTFY_TOPIC` (Settings → Secrets and variables → Actions), không nằm trong code.
- Đổi tuyến: sửa `config.json` trên GitHub (bấm biểu tượng bút chì) rồi Commit.
- Thử thông báo: tab Actions → futa-watch → Run workflow → tick "Chi ban thu thong bao ntfy".
- Tắt: tab Actions → futa-watch → `...` → Disable workflow.
- GitHub tự tắt lịch chạy nếu repo không có thay đổi nào trong 60 ngày.
