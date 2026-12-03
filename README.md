---
title: Chinese Learning App
emoji: 🇨🇳
colorFrom: red
colorTo: slate
sdk: docker
app_port: 7860
pinned: false
---

# App Học Tiếng Trung — Quản Lý Từ Vựng (Local & Public)

Ứng dụng quản lý từ vựng tiếng Trung gọn nhẹ, đồng bộ trực tiếp giữa **máy tính** và **điện thoại** (hỗ trợ truy cập từ mọi mạng Internet).

## Công nghệ sử dụng (tối ưu & không cần cài thư viện ngoài)
- **Backend:** Python 3 chuẩn (`http.server.ThreadingHTTPServer` + `sqlite3` + HMAC Auth) — khởi động tức thì, tốn rất ít RAM, không cần `pip install`.
- **Database:** SQLite (`data/vocab.db`) lưu cục bộ trên máy tính.
- **Frontend:** HTML / CSS / JavaScript thuần (Mobile-first PWA), hỗ trợ phát âm tiếng Trung (`zh-CN`), ẩn/hiện Pinyin & Nghĩa, tìm kiếm, lọc theo chủ đề, xuất/nhập JSON.

---

## Cách 1: Chạy Local (cùng mạng Wi-Fi)
1. Đảm bảo máy tính đã cài **Python 3** (`https://www.python.org/downloads/`).
2. Nhấp đúp vào **`start_local.bat`**.
3. Mở trình duyệt:
   - Trên máy tính: `http://localhost:8765`
   - Trên điện thoại (cùng Wi-Fi): mở địa chỉ `http://<IP-máy-tính>:8765` hiển thị trên màn hình console.
4. Nhập mã PIN mặc định: **`1234`** (bạn nên đổi ngay trong mục **⚙️ Cài đặt**).

---

## Cách 2: Publish để vào từ MỌI MẠNG (4G/5G/Wi-Fi bất kỳ)

### Lựa chọn A: Dùng Cloudflare Tunnel (miễn phí, dữ liệu vẫn nằm trên máy bạn)
1. Cài `cloudflared` (chỉ làm 1 lần) bằng PowerShell/CMD:
   ```powershell
   winget install Cloudflare.cloudflared
   ```
2. Nhấp đúp **`start_public.bat`**.
3. Màn hình sẽ hiện một đường link dạng `https://xxxxx.trycloudflare.com`.
4. Mở link đó trên điện thoại bằng **bất kỳ mạng nào** (4G, 5G, Wi-Fi công ty...).
   - Trên iPhone (Safari): bấm nút **Chia sẻ -> Thêm vào MH chính** để dùng như app.
   - Trên Android (Chrome): bấm **Menu (⋮) -> Thêm vào màn hình chính**.

> **Lưu ý:** Khi publish ra mạng ngoài, luôn giữ mã PIN bảo vệ (đổi mã PIN mạnh trong **⚙️ Cài đặt**).

### Lựa chọn B: Đưa lên Cloud chạy 24/7 (không cần bật máy tính)
Vì app không phụ thuộc thư viện ngoài, bạn có thể đẩy thư mục này lên các nền tảng miễn phí như **Render**, **Railway**, hoặc **Fly.io** với lệnh khởi chạy:
```bash
python server.py
```
Và cấu hình biến môi trường:
- `PORT`: cổng dịch vụ (nền tảng cloud tự cấp)
- `APP_PIN`: mã PIN đăng nhập của riêng bạn

---

## Tính năng hiện có (Bước 1)
- Thêm / Sửa / Xóa từ vựng: **Hán tự**, **Pinyin**, **Nghĩa tiếng Việt**, **Chủ đề / HSK**, **Câu ví dụ**, **Ghi chú**.
- Tìm kiếm nhanh theo Hán tự, Pinyin, Nghĩa hoặc Ghi chú; lọc theo chủ đề.
- Phát âm tiếng Trung trực tiếp (nút 🔊).
- Chế độ ẩn Pinyin / ẩn Nghĩa để tự kiểm tra trí nhớ.
- Sao lưu & khôi phục dữ liệu bằng file JSON.
- Bảo vệ bằng mã PIN khi truy cập từ mạng ngoài.
