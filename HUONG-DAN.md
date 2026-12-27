# Hướng dẫn cài đặt Soft Việt Studio 2.4.1

**Bản 2.4.1 sửa lỗi Python trả mã 1 do Pillow 12.4.0 không có trên PyPI.** Nếu đã cài dở 2.4.0, hãy tải ZIP mới, đóng trình cài đặt cũ và chạy EXE mới, chọn lại thư mục cài đã được bộ cài quản lý. Không xóa dữ liệu. Bản vá chỉ thay bộ cài, không đổi tính năng Studio 2.4.

1. Truy cập [repo chính thức](https://github.com/greatman1612/SoftVietStudio) và tải [bộ cài ZIP](https://github.com/greatman1612/SoftVietStudio/raw/refs/heads/main/download/SoftViet-Studio-2.4.1-Hotfix.zip). Giải nén ZIP, đọc tài liệu TXT đi kèm.
2. Kiểm tra SHA-256 với tệp [SHA256SUMS.txt](download/SHA256SUMS.txt). Mở PowerShell trong thư mục giải nén và chạy `Get-FileHash -Algorithm SHA256 .\SoftViet-Studio-Setup-2.4.1.exe`. Đối chiếu giá trị. EXE chưa ký chứng thư thương mại; chỉ chạy bản từ nguồn chính thức đã xác minh, không tắt cơ chế bảo mật.
3. Chạy EXE, xem cấu hình, chọn thư mục trống hoặc thư mục đã do bộ cài quản lý. Chọn **Tự động**, **CPU** nếu không có NVIDIA tương thích, hoặc **GPU** nếu đáp ứng yêu cầu bộ cài. Cần Windows 10/11 x64; CPU/RAM và dung lượng theo README.
4. Bật tùy chọn tiếng Anh nếu cần. Cài đặt lần đầu dùng internet để lấy Python (nếu chưa có Python 3.13 x64 phù hợp), thư viện và model từ nguồn chính thức. Quá trình có thể mất thời gian do kích thước model. Không đóng cửa sổ trong khi đang ở bước tải hoặc kiểm thử.
5. Khi bộ cài báo hoàn tất, mở **Soft Việt Studio** trong Start Menu hoặc Desktop. Chọn Tiếng Việt / English, lọc giọng theo giới tính và vùng, nhập văn bản, nghe thử và tạo WAV. Tiếng Việt 48 kHz, English 24 kHz; Kokoro chạy CPU.
6. Với giọng trẻ em, chọn Phong cách giọng đọc → Trẻ em (mô phỏng). Giọng này là hiệu ứng nhân vật tổng hợp, không phải giọng trẻ em thật. Với Clone, chỉ dùng đoạn mẫu 3–8 giây đã được cấp quyền; lưu vào thư viện nếu muốn sử dụng lại.
7. File WAV và thư viện cá nhân nằm trong thư mục data của bản cài. Nâng cấp bằng cùng thư mục do bộ cài quản lý. Sao lưu data trước khi đổi máy/gỡ. Không cài chồng vào thư mục không do bộ cài quản lý.
8. Nếu lỗi, xem nhật ký setup-*.log, kiểm tra kết nối, dung lượng và cấu hình, thử CPU khi GPU không đáp ứng. Không tắt antivirus/SmartScreen.

**Soft Việt Digital** • [softviet.vn](https://softviet.vn) • Zalo 0972.555.414

