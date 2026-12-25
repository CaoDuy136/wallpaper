# Hướng dẫn biên dịch Báo cáo LaTeX (`report/main.tex`)

Tệp `main.tex` đã được cấu hình chuẩn tiếng Việt (`utf8` + `T5` + `babel[vietnamese]`), tích hợp sẵn sơ đồ kiến trúc vector **TikZ** và tài liệu tham khảo nên có thể xuất ra file **PDF hoàn chỉnh chỉ trong 1 bước**.

## Cách 1: Biên dịch nhanh trên Overleaf (Khuyên dùng)
1. Truy cập [overleaf.com](https://www.overleaf.com/) → **New Project → Blank Project**.
2. Dán toàn bộ nội dung tệp `report/main.tex` vào tệp `main.tex` trên Overleaf (hoặc upload file).
3. Đảm bảo mục **Menu → Compiler** đang chọn **pdfLaTeX** (mặc định của Overleaf).
4. Nhấn **Recompile** để xem và tải file PDF.

> **Mẹo điền thông tin cá nhân:** Sửa 4 dòng trong khối `\begin{titlepage}` ở đầu `main.tex` (`[TÊN TRƯỜNG ĐẠI HỌC CỦA BẠN]`, `[Học vị, Họ và tên GVHD]`, `[Họ và tên sinh viên]`, `[MSSV]`).

## Cách 2: Biên dịch cục bộ trên Windows (MiKTeX / TeX Live)
```powershell
cd d:\pr1\report
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```
*(Chạy 2 lần để tự động cập nhật Mục lục, Danh mục bảng và Danh mục hình vẽ.)*
