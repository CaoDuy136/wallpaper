# WallMotion — Download Landing Page (`web/`)

Trang giới thiệu và tải xuống ứng dụng hình nền động **WallMotion** cho Windows 10/11 — xây dựng bằng **HTML5 + Tailwind CSS CDN + JavaScript thuần**, không cần bước build, sẵn sàng deploy miễn phí lên **GitHub Pages** hoặc **Vercel**.

## Cấu trúc thư mục

```text
web/
├── index.html    # Giao diện Landing Page đầy đủ 6+ section chuẩn UI/UX
├── styles.css    # Dark mode (#090D16), glassmorphism, spotlight & scroll reveal
├── app.js        # Biến cấu hình phát hành, GitHub Releases API & Canvas mockup
├── favicon.svg   # Logo vector WallMotion
└── README.md     # Hướng dẫn cấu hình & triển khai miễn phí
```

## 1. Cấu hình sau khi build file `.exe`

Mở tệp `web/app.js` và cập nhật 4 biến ở ngay đầu tệp:

```js
const DOWNLOAD_URL =
  "https://github.com/<owner>/<repo>/releases/download/v1.0.0/WallMotion-Setup-v1.0.0.exe";
const APP_VERSION = "v1.0.0";
const FILE_SIZE = "28.4 MB";
const SHA256_HASH = "<chuỗi SHA-256 lấy từ PowerShell>";
```

Lấy mã băm **SHA-256** nhanh trên Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 .\WallMotion-Setup-v1.0.0.exe
```

> **Tự động cập nhật từ GitHub Releases (Tùy chọn):** Nếu bạn điền `const GITHUB_REPO = "<owner>/<repo>";` trong `web/app.js`, trang sẽ tự động gọi GitHub API lấy phiên bản mới nhất, link tải `.exe`, dung lượng và số lượt tải.

## 2. Deploy miễn phí

### Cách 1: GitHub Pages
1. Push mã nguồn kèm thư mục `web/` lên repository GitHub.
2. Vào **Settings → Pages → Build and deployment**.
3. Chọn triển khai từ branch `main` (chỉ định thư mục `/web` hoặc dùng GitHub Actions upload thư mục `web/`).

### Cách 2: Vercel
1. Đăng nhập [vercel.com](https://vercel.com) và chọn **Add New Project** → kết nối repo GitHub.
2. Trong phần cấu hình, đặt **Root Directory** là `web` và **Framework Preset** là `Other` (không cần lệnh Build).
3. Nhấn **Deploy** là hoàn tất.
