# Cài đặt và nâng cấp Soft Việt Studio 2.6.4

**Tải bản ổn định:** [GitHub Releases](https://github.com/greatman1612/SoftVietStudio/releases/latest) → Assets.
Chọn đúng gói hệ điều hành và phiên bản. Nếu 2.6.4 chưa được phát hành, hãy dùng
bản ổn định mới nhất đã công bố. Không dùng tệp từ nhánh phát triển hoặc CI.

**macOS:** chọn DMG và tệp SHA-256 tương ứng trong Assets, xem [hướng dẫn
macOS riêng](macos/HUONG-DAN-MACOS.txt) (Apple Silicon/Intel, macOS 14+).
Các bước EXE bên dưới dành cho Windows.

1. Tải ZIP Windows cùng tệp SHA-256 của phiên bản đã chọn. Giải nén, rồi đối
   chiếu chuỗi SHA-256 công bố với kết quả PowerShell của tệp EXE và, nếu có,
   tệp ZIP. Ví dụ cho 2.6.4:

   ```powershell
   Get-FileHash -Algorithm SHA256 .\SoftViet-Studio-Setup-2.6.4.exe
   ```

   Thay tên tệp theo phiên bản thực tế. Bộ cài chưa có chữ ký số thương mại;
   không vô hiệu hóa antivirus hoặc SmartScreen, chỉ chạy tệp từ nguồn chính
   thức đã xác minh.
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
   chọn tốc độ 0,65x–1,50x, nhập nội dung tối đa 100.000 ký tự mỗi lượt,
   nghe thử và tạo WAV. 1x là tốc độ nguyên bản; tăng giảm để khớp nhịp đọc.
   Studio tự chia văn bản thành các đoạn nhỏ, giữ đúng giọng và tốc độ, rồi
   ghép thành một file WAV và một mục lịch sử. Tiến độ hiển thị số đoạn đã xong.
   Có thể bấm **Hủy tạo**; Studio dừng sau đoạn đang xử lý và không lưu WAV
   chưa hoàn chỉnh. Nội dung rất dài có thể mất nhiều thời gian và cần vài GB
   ổ trống tùy giọng, ngôn ngữ và tốc độ; nếu thiếu chỗ, hãy chia thành nhiều
   lượt nhỏ. Không đóng cưỡng bức chương trình trong lúc đang xuất file.
6. Clone chỉ dùng mẫu có quyền sử dụng (WAV/FLAC rõ 3–8 giây, một người nói).
   Giọng trẻ em mô phỏng được tổng hợp từ preset, không dùng mẫu ghi âm trẻ em.
7. Lịch sử và thư viện giọng được lưu trong thư mục data; không xóa thư mục
   này khi nâng cấp. Bản cài không chứa dữ liệu khách hàng.
8. Nếu có lỗi, ghi lại đường dẫn log setup-*.log, cấu hình máy, chế độ CPU/GPU
   và gửi hỗ trợ. Không gửi file giọng, dữ liệu riêng hoặc khóa tài khoản nếu
   không cần thiết. Không xóa các phiên bản đang dùng trước khi có bản thay thế.

## Xử lý lỗi “Không khởi chạy được Python đã cài” ở bản 2.6.3

- Dùng bộ cài 2.6.4 đã xác minh, đóng Studio và sao lưu `data`. Chọn đúng thư mục cài đặt cũ nếu nâng cấp; không cần đổi tên thư mục hoặc chuyển GPU sang CPU để xử lý lỗi Python.
- Bộ cài mới giải nén Python riêng từ gói ZIP chính thức, kể cả máy đã cài Python hoặc còn thông tin đăng ký cũ. Không gỡ Python đã có và không sửa PATH của Windows.
- Nếu vẫn lỗi, gửi đúng tệp `setup-*.log` mới; nhật ký chứa kết quả kiểm tra Python. Không xóa dữ liệu hay phiên bản cũ, không tắt antivirus/SmartScreen.

## Dọn phiên bản Windows cũ (không bắt buộc)

- Việc dọn dẹp chỉ thực hiện khi người dùng chủ động yêu cầu và xác nhận.
  Không tự động xóa môi trường cài đặt khi nâng cấp.
- Đóng Studio và sao lưu thư mục `data`. Mở lại bộ cài, chọn đúng thư mục
  cài đặt đang dùng rồi bấm **Dung lượng...**. Cửa sổ quản lý hiển thị ổ trống,
  danh sách các bản cũ hợp lệ cùng dung lượng dự kiến và các mục được bảo vệ.
- Không có mục nào được đánh dấu sẵn. Chọn riêng mục muốn dọn, bấm **Xóa mục
  đã chọn**, kiểm tra đường dẫn và dung lượng dự kiến rồi xác nhận. Kết quả
  hiển thị dung lượng ổ trống trước và sau khi dọn.
- Bộ cài giữ bản đang hoạt động, bản trước để khôi phục, bản đang chạy hoặc
  đang chuẩn bị, liên kết thư mục, môi trường/mô hình Kokoro (English) và toàn
  bộ dữ liệu cá nhân. Các phiên bản có runtime, model hoặc tệp không nhận
  diện được cũng được bảo vệ. Không tự xóa các thư mục này bằng tay.
- Nếu gặp lỗi hoặc muốn quay lại phiên bản trước, giữ nguyên các bản còn lại
  và liên hệ hỗ trợ kèm log setup; không gửi WAV, mẫu giọng hoặc dữ liệu riêng.

Soft Việt Digital • softviet.vn • Zalo 0972.555.414

## Theo dõi tiến trình và lưu trữ audio

Nhập văn bản, chọn giọng rồi bấm **Tạo WAV**. Theo dõi thanh tiến trình bên dưới ứng dụng (kể cả khi chuyển tab): tỷ lệ phần trăm, số đoạn đã xong, thời gian đã chạy và thời gian còn lại ước tính sau ít nhất hai đoạn. Không tự tăng phần trăm theo thời gian; chỉ hiển thị 100% khi hoàn tất. Hủy sau đoạn đang xử lý nếu cần; không có WAV chưa hoàn thành.

Trong tab **Lưu trữ & xuất**, chọn thư mục đầu ra và một trong các chế độ: chỉ WAV, WAV + nội dung TXT hoặc WAV + TXT + JSON. Cấu hình mới áp dụng cho các tác vụ tiếp theo; lịch sử và thư viện giọng trước đó được giữ nguyên.

## File TXT dài, giao diện và cập nhật

- **Mở TXT** hoặc Ctrl+O, chọn tệp UTF-8/UTF-16 BOM tới 2 triệu ký tự (8 MB); chọn giọng, tốc độ, WAV/FLAC rồi **Tạo / tiếp tục TXT**. WAV chuẩn giới hạn 4 GiB; FLAC được khuyên dùng cho sách dài.
- Khi tạm dừng hoặc lỗi, các đoạn đã hoàn thành được lưu trong thư mục đầu ra. Chọn lại cùng nội dung TXT, giọng, tốc độ, chất lượng và thư mục để tiếp tục. Chỉ xuất một file audio, đoạn tạm được dọn khi hoàn tất.
- **Giới thiệu** cho phép kiểm tra bản mới ngay, mở GitHub Releases hoặc tắt kiểm tra tự động. Mất Internet không ảnh hưởng đến tạo giọng. Bản 2.5.x cần cập nhật một lần để có chức năng thông báo.
- Nút **Ủng hộ · Donate** là tự nguyện; phần mềm không thực hiện giao dịch.
