<div align="center">

# WallMotion

**Ứng dụng Hình nền động siêu nhẹ cho Windows 10/11 (64-bit)**  
*Biến video MP4, WebM và ảnh động GIF thành hình nền Desktop mượt mà — tự động tạm dừng khi chơi game.*

[![Release](https://img.shields.io/badge/Release-v1.0.0-2563EB?style=for-the-badge&logo=github)](https://github.com/CaoDuy136/wallpaper/releases/latest)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011%20(64--bit)-0078D6?style=for-the-badge&logo=windows)](https://github.com/CaoDuy136/wallpaper/releases/download/v1.0.0/WallMotion-Setup-v1.0.0.exe)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/Pytest-14%2F14%20Passed-059669?style=for-the-badge&logo=pytest&logoColor=white)](tests/)

<br />

<a href="https://github.com/CaoDuy136/wallpaper/releases/download/v1.0.0/WallMotion-Setup-v1.0.0.exe">
  <img src="https://img.shields.io/badge/%E2%AC%87%20T%E1%BA%A3i%20v%E1%BB%81%20cho%20Windows%20(.exe)-v1.0.0%20%C2%B7%2059.3%20MB-6366F1?style=for-the-badge" alt="Tải về WallMotion cho Windows (.exe)" />
</a>

</div>

---

## Tổng quan

**WallMotion** là đồ án môn học (**Project 1**) xây dựng ứng dụng hình nền động mã nguồn mở cho Windows 10/11, tham khảo kiến trúc tách lõi **WorkerW** của Lively Wallpaper và tối ưu tương thích trực tiếp cơ chế **Raised Desktop** trên Windows 11 24H2/25H2 (Build 26xxx).

Ứng dụng tách hoàn toàn tiến trình phát video bằng **PyAV + Win32 `StretchDIBits` (zero-copy BGRA32)** khỏi giao diện điều khiển **CustomTkinter**, giúp giao diện không giật lag và tiết kiệm tối đa RAM/CPU khi làm việc hoặc chơi game.

---

## Hình ảnh thực tế

| Giao diện chính WallMotion Studio | Hình nền chạy thật trên Windows 11 |
| :---: | :---: |
| ![WallMotion Studio UI](assets/screenshots/wallmotion-studio.png) | ![WallMotion on Windows 11 Desktop](assets/screenshots/windows11-desktop.png) |

| Hộp thoại xác nhận thoát Obsidian Glass | Trang Web giới thiệu & tải xuống (`web/`) |
| :---: | :---: |
| ![Exit Confirmation Dialog](assets/screenshots/exit-dialog.png) | ![WallMotion Landing Page](assets/screenshots/web-landing-page.png) |

---

## Tính năng nổi bật

- **Hỗ trợ đa định dạng media:** MP4 (H.264/HEVC), WebM và GIF (hỗ trợ độ phân giải lên đến 2K/4K), tự động quét thư mục `wallpapers/` và trích xuất ảnh bìa tỉ lệ `16:9`.
- **Gắn nền phía sau icon Desktop (`WorkerW` & Win11 Raised Desktop):** Tạo cửa sổ con `WS_EX_LAYERED` trực tiếp thuộc `Progman` nằm sau `SHELLDLL_DefView`, giữ nguyên tương tác chuột với biểu tượng Desktop và tự khôi phục hình nền tĩnh gốc khi dừng.
- **Tiến trình phát độc lập siêu nhẹ:** Chạy riêng ở mức ưu tiên thấp (`BELOW_NORMAL_PRIORITY_CLASS`), giải mã đơn luồng PyAV (`thread_type="SLICE"`, `thread_count=1`) và vẽ trực tiếp qua `StretchDIBits`.
- **Auto-Pause thông minh tối ưu FPS:** Tự động tạm dừng phát và xả bộ nhớ (`EmptyWorkingSet`) khi phát hiện game/ứng dụng toàn màn hình (≥ 98% diện tích màn hình) hoặc khi laptop chạy pin — đưa tiến trình phát về **0.0% CPU** và **7.4 MB RAM**.
- **Đa màn hình & Chế độ tỉ lệ:** Chọn màn hình cụ thể hoặc kéo dài toàn dải (**Span**), hỗ trợ `Fill`, `Fit`, `Stretch` và cửa sổ **Xem thử** riêng biệt.
- **Khóa đơn tiến trình & System Tray sạch:** Sử dụng Win32 Named Mutex chống nhân bản nhiều icon ở khay hệ thống, kèm hộp thoại xác nhận thoát bo góc Win11 (**Thu xuống khay** / **Thoát hoàn toàn**).
- **Trang Web phân phối tích hợp (`web/`):** Dark Mode hiện đại, mockup Windows 11 tương tác 60 FPS bằng Canvas, hiển thị mã **SHA-256**, tự đồng bộ GitHub Releases API và hướng dẫn xử lý SmartScreen.

---

## Kết quả tối ưu hiệu năng (Thực đo trên Windows 11)

| Kịch bản kiểm thử | Trước tối ưu (OpenCV) | Sau tối ưu (PyAV phát) | Khi Auto-Pause (Chơi game) |
| :--- | :---: | :---: | :---: |
| **Video HD 720p** (`7.7 MB`) | `104.1 MB` RAM | **`57.8 MB` RAM** | **`7.4 MB` RAM · `0.0%` CPU** |
| **Video 2K QHD** (`2560×1440`, `59 MB`) | `286.9 MB` RSS (`979 MB` Private) | **`105.3 MB` RSS** (`95.5 MB` Private) | **`7.4 MB` RAM · `0.0%` CPU** |

> Giảm **63% RSS** và thấp hơn **10× Private Commit** trên video 2K QHD so với bản OpenCV đa luồng ban đầu.

---

## Tải xuống & Xác minh an toàn

1. Tải bản chạy trực tiếp không cần cài đặt Python:  
   **[WallMotion-Setup-v1.0.0.exe](https://github.com/CaoDuy136/wallpaper/releases/download/v1.0.0/WallMotion-Setup-v1.0.0.exe)** (`59.3 MB` · Windows 10/11 64-bit)
2. Kiểm tra tính toàn vẹn tệp bằng **PowerShell**:
   ```powershell
   Get-FileHash -Algorithm SHA256 .\WallMotion-Setup-v1.0.0.exe
   ```
   **Mã SHA-256 chính thức (`v1.0.0`):**
   ```text
   f78a3e5860c8a5f9d95a6465ed5659a27d6cd423cab8188f49d91968830c66e2
   ```
3. **Lưu ý Windows SmartScreen:** Vì tệp `.exe` mã nguồn mở chưa mua chứng thư ký số thương mại (EV Code Signing), nếu Windows Defender SmartScreen hiện cảnh báo *Windows protected your PC*, bạn chọn **More info** → **Run anyway**.

---

## Chạy từ mã nguồn & Đóng gói

### Yêu cầu hệ thống
- Windows 10 (1903+) hoặc Windows 11 (64-bit)
- Python `3.10+` (khuyến nghị Python `3.12`)

### 1. Cài đặt và chạy ứng dụng Desktop
```powershell
git clone https://github.com/CaoDuy136/wallpaper.git
cd wallpaper

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Chạy ứng dụng (hoặc nhấp đúp file Run_WallMotion.bat)
.\.venv\Scripts\pythonw.exe main.py
```
> Chép các video `.mp4`, `.webm` hoặc `.gif` yêu thích vào thư mục `wallpapers/` (hoặc bấm nút **+ Thêm Video / GIF** trong ứng dụng).

### 2. Chạy bộ kiểm thử tự động (`pytest`)
```powershell
.\.venv\Scripts\python.exe -m pytest -v tests
```
Kết quả chuẩn: **14/14 passed** (kiểm thử cấu hình, thư viện media, giải mã PyAV, Win32 WorkerW, Auto-Pause, UI smoke test và tính toàn vẹn trang Web).

### 3. Tự đóng gói thành file `.exe` độc lập
```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```
File đóng gói xuất ra tại `dist\WallMotion-Setup-v1.0.0.exe` kèm dung lượng và mã `SHA-256`.

---

## Cấu trúc thư mục dự án

```text
wallpaper/
├── main.py                  # Điểm khởi chạy chính (Single-Instance Mutex + --player-worker)
├── Run_WallMotion.bat       # Trình khởi chạy nhanh bằng pythonw.exe (không hiện cửa sổ console)
├── build_exe.ps1            # Script đóng gói PyInstaller (.exe) + tự in mã SHA-256
├── requirements.txt         # Danh sách thư viện Python phụ thuộc
├── core/                    # Lõi xử lý nền
│   ├── win32_workerw.py     # Gắn lớp nền WorkerW / Windows 11 Raised Desktop & đa màn hình
│   ├── player_worker.py     # Tiến trình phát độc lập PyAV + Win32 StretchDIBits zero-copy
│   ├── wallpaper_window.py  # Quản lý vòng đời subprocess & dọn sạch cây tiến trình
│   ├── performance_monitor.py # Giám sát game toàn màn hình, pin laptop, CPU & RAM toàn cây
│   ├── media_engine.py      # Đọc metadata video/GIF và tạo ảnh bìa 16:9
│   ├── library_manager.py   # Tự động quét & quản lý thư viện wallpapers/
│   ├── single_instance.py   # Khóa đơn tiến trình Win32 Named Mutex
│   ├── tray_service.py      # Quản lý biểu tượng khay hệ thống (pystray)
│   └── config.py            # Lưu trữ cấu hình người dùng (data/settings.json)
├── ui/                      # Giao diện Desktop CustomTkinter
│   ├── main_window.py       # Cửa sổ Studio Dark/Light & hộp thoại thoát Obsidian Glass
│   ├── icons.py             # Bộ icon vector PIL 3x supersampled
│   └── theme.py             # Bảng màu & kiểu chữ Studio UI
├── web/                     # Trang Web giới thiệu & tải xuống (HTML5 + Tailwind CSS + JS)
├── tests/                   # 14 bài kiểm thử tự động pytest
├── report/                  # Báo cáo đồ án LaTeX (main.tex, main.pdf, references.bib)
├── slides/                  # Slide thuyết trình PowerPoint chuẩn mẫu HUST (12 slide)
└── assets/screenshots/      # Ảnh chụp thực tế dùng cho README
```

---

## Tài liệu kèm theo trong kho mã nguồn

- **Báo cáo đồ án (LaTeX / PDF):** [`report/main.pdf`](report/main.pdf) · [`report/main.tex`](report/main.tex)
- **Slide thuyết trình (12 slide mẫu HUST):** [`slides/WallMotion_Presentation.pptx`](slides/WallMotion_Presentation.pptx)
- **Hướng dẫn deploy trang Web tải xuống:** [`web/README.md`](web/README.md)

---

<div align="center">
  <sub>WallMotion v1.0.0 — Miễn phí, mã nguồn mở, chạy 100% cục bộ và không thu thập dữ liệu người dùng.</sub>
</div>
