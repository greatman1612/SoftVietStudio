# Cài đặt và nâng cấp Soft Việt Studio 2.5.0

**macOS:** [Tải DMG](https://github.com/greatman1612/SoftVietStudio/releases/download/v2.5.0/SoftViet-Studio-2.5.0-macOS.dmg) và xem [hướng dẫn macOS riêng](macos/HUONG-DAN-MACOS.txt). Apple Silicon/Intel, macOS 14+. Các bước EXE bên dưới dành cho Windows.

1. Tải ZIP từ [GitHub Releases](https://github.com/greatman1612/SoftVietStudio/releases/latest)
   và giải nén. Đối chiếu SHA-256 công bố bằng PowerShell:
   Get-FileHash -Algorithm SHA256 .\SoftViet-Studio-Setup-2.5.0.exe.
   Bộ cài chưa có chữ ký số thương mại; không vô hiệu hóa antivirus hoặc
   SmartScreen, chỉ chạy tệp từ nguồn chính thức đã xác minh.
2. Đóng Soft Việt Studio nếu đang chạy. Với khách đang dùng bộ cài cũ, chọn
   lại đúng thư mục cài đã do bộ cài quản lý. Không chọn thư mục của chương
   trình khác. Sao lưu toàn bộ thư mục data trước khi nâng cấp.
3. Chọn Tự động / CPU / GPU. Xem dung lượng ổ trống; nâng cấp cần thêm chỗ
   cho môi trường phiên bản mới để không làm mất bản đang dùng. Cần mạng
   để tải Python, thư viện và mô hình nếu chưa có.
4. Có thể bỏ chọn tiếng Anh khi chỉ cần tiếng Việt. Nếu tiếng Anh chưa
   chuẩn bị thành công, xem cảnh báo và nhật ký; không mất chức năng tiếng
   Việt đã kiểm thử. Có thể cài bổ sung sau bằng bộ cài cùng thư mục.
5. Sau khi bộ cài báo hoàn tất, mở shortcut Soft Việt Studio. Lọc giọng,
   chọn tốc độ 0,65x–1,50x, nhập nội dung tối đa 6.000 ký tự, nghe thử và
   xuất WAV. 1x là tốc độ nguyên bản; tăng giảm để khớp nhịp đọc.
6. Clone chỉ dùng mẫu có quyền sử dụng (WAV/FLAC rõ 3–8 giây, một người nói).
   Giọng trẻ em mô phỏng được tổng hợp từ preset, không dùng mẫu ghi âm trẻ em.
7. Lịch sử và thư viện giọng được lưu trong thư mục data; không xóa thư mục
   này khi nâng cấp. Bản cài không chứa dữ liệu khách hàng.
8. Nếu có lỗi, ghi lại đường dẫn log setup-*.log, cấu hình máy, chế độ CPU/GPU
   và gửi hỗ trợ. Không gửi file giọng, dữ liệu riêng hoặc khóa tài khoản nếu
   không cần thiết. Không xóa các phiên bản đang dùng trước khi có bản thay thế.

Soft Việt Digital • softviet.vn • Zalo 0972.555.414
