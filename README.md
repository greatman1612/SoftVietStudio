# Soft Việt Studio 2.6.4

**Soft Việt Digital · Giải pháp số và chuyển đổi số cho doanh nghiệp.**

Soft Việt Studio là giao diện Windows và macOS độc lập của Soft Việt Digital, sử dụng
VieNeu-TTS v3 Turbo cho tiếng Việt và Kokoro-82M cho tiếng Anh. Sau khi cài
thành công và tải mô hình, có thể tạo âm thanh ngay trên máy, không cần
tài khoản hay API key.

## Tải về

- [Windows: bộ cài ZIP/EXE chính thức mới nhất](https://github.com/greatman1612/SoftVietStudio/releases/latest) — mở **Assets** và chọn gói Windows.
- [macOS: bộ cài DMG chính thức mới nhất](https://github.com/greatman1612/SoftVietStudio/releases/latest) — mở **Assets** và chọn gói macOS; nếu bản mới nhất chưa có DMG, xem lịch sử phát hành để chọn bản macOS gần nhất.
- [Hướng dẫn cài đặt và nâng cấp](HUONG-DAN.md) · [Lịch sử phiên bản](https://github.com/greatman1612/SoftVietStudio/releases)

Tải tệp kiểm tra SHA-256 tương ứng với gói và phiên bản bạn chọn. Trang Releases
là nơi phát hành chính thức; mã nguồn trên nhánh đang phát triển và tệp CI không
phải bộ cài phát hành. Nếu phiên bản 2.6.4 chưa xuất hiện tại Releases, hãy dùng
bản ổn định đã công bố. Không tải bộ cài từ liên kết lạ, không vô hiệu hóa
SmartScreen, antivirus hoặc các tính năng bảo mật của hệ điều hành. Bản Windows
chưa có chữ ký mã thương mại. Không cài bản 2.4.0 vì lỗi phụ thuộc đã xác nhận.

## Bản sửa cài đặt Windows 2.6.4

Runtime Python chính thức được giải nén trực tiếp từ ZIP đầy đủ CPython 3.13.17 x64, kiểm tra SHA-256 và tạo môi trường riêng. Không gọi bộ cài Python MSI, không thay đổi Python hệ thống/PATH. Xử lý trường hợp bộ cài 2.6.3 không khởi chạy được Python sau khi cập nhật. Giữ dữ liệu và bản cũ cho đến khi bản mới được kiểm thử và kích hoạt.

## Bộ cài macOS

- Apple Silicon và Intel, macOS 14 trở lên. Sử dụng CPU ONNX và Python riêng cục bộ;
  không cần Homebrew hoặc GPU.
- Kéo ứng dụng vào Applications, mở và chọn cài đặt lần đầu. Sau khi chuẩn bị
  thành công có thể dùng offline, gồm tiếng Việt, clone, tiếng Anh tùy chọn.
- Ứng dụng ký ad-hoc, chưa ký Apple Developer ID/notarized. Xác minh nguồn và
  SHA-256, không tắt bảo mật hệ điều hành.
- [Hướng dẫn macOS](macos/HUONG-DAN-MACOS.txt) · [Mã đóng gói](macos/README.md)
  · [Kiểm thử tự động](https://github.com/greatman1612/SoftVietStudio/actions)

## Tính năng

- Mở file TXT UTF-8 hoặc UTF-16 BOM tới 2.000.000 ký tự (8 MB); tự chia đoạn, lưu checkpoint để tiếp tục với cùng nội dung/giọng/cài đặt/thư mục đầu ra. Chỉ xuất một WAV hoặc FLAC; chọn FLAC cho nội dung rất dài để tránh giới hạn WAV 4 GiB.
- Giao diện studio sáng/tối, xem trước TXT, thanh thao tác cố định, lọc giọng, dialog Giới thiệu mới và nút Donate tự nguyện.
- Tự kiểm tra bản phát hành công khai trên GitHub khi mở (lưu kết quả 30 phút), có thể tắt hoặc kiểm tra thủ công. Không tự tải/cài đặt, không gửi văn bản, giọng đọc hoặc dữ liệu lịch sử.

- 25 giọng tiếng Việt gốc + 6 giọng trẻ em mô phỏng.
- Khi cài thành công Kokoro (tùy chọn): 28 giọng Anh-Mỹ/Anh-Anh + 4 giọng trẻ em
  mô phỏng, tổng cộng 63 lựa chọn từ hai bộ máy.
- Tạo nội dung dài đến 100.000 ký tự mỗi lượt cho giọng Việt, Anh, clone, thư
  viện và giọng trẻ em mô phỏng; tự chia đoạn và ghép thành một WAV, một mục
  lịch sử. Hiển thị tiến độ, có thể hủy sau đoạn đang xử lý; không lưu bản
  WAV chưa hoàn chỉnh. Nội dung dài cần nhiều thời gian và dung lượng trống.
- Thanh tiến trình toàn ứng dụng: số đoạn đã hoàn thành, tỷ lệ phần trăm, thời gian đã chạy, thời gian còn lại ước tính khi đủ dữ liệu; phân biệt lưu WAV và ghi lịch sử. Chỉ báo 100% khi hoàn tất.
- Tab **Lưu trữ & xuất** cho phép chọn thư mục đầu ra, chỉ WAV hoặc WAV cùng nội dung (.txt) và thông tin (.json); lịch sử cũ vẫn được giữ.
- Điều chỉnh tốc độ 0,65x–1,50x, áp dụng nghe thử và xuất WAV cho giọng Việt,
  Anh, clone và giọng thư viện; ghi nhớ tốc độ gần nhất.
- Lọc theo tên, giới tính, vùng miền/phong cách; lịch sử, thư viện mẫu giọng
  được phép, nghe thử; WAV tiếng Việt 48 kHz và tiếng Anh 24 kHz.
- Dữ liệu cá nhân lưu cục bộ. Giọng trẻ em là giọng nhân vật tổng hợp, không
  phải mẫu thu âm của trẻ em.

## Cấu hình Windows khuyến nghị

Windows 10/11 x64 (AMD64); RAM khoảng 8 GB tối thiểu, 16 GB trở lên khuyến
nghị, CPU Core i5/Ryzen 5 hoặc tương đương. Dung lượng tùy chế độ và số bản
cài giữ lại; riêng một bản cài CPU cần khoảng 8 GiB, GPU khoảng 20 GiB, thêm
dung lượng tiếng Anh khi chọn cài Kokoro. GPU dùng NVIDIA tương thích CUDA
12.8, bộ cài kiểm tra VRAM 6 GiB và driver >= 570.65. Windows ARM64 chưa được
hỗ trợ.

## Nâng cấp và bảo trì an toàn trên Windows

Mở bộ cài chính thức, đóng Studio trước khi nâng cấp và chọn đúng thư mục
đã do bộ cài quản lý. Sao lưu thư mục `data` trước khi thao tác. Mỗi phiên bản
được chuẩn bị trong môi trường riêng; tránh xóa bản đang hoạt động khi bản mới
chưa được xác nhận. Chức năng dọn bản cũ là tùy chọn, không tự xóa sau khi cài đặt hoặc nâng cấp.
Trong bộ cài chọn **Dung lượng...**, xem các mục có thể dọn cùng dung lượng
ước tính; không có mục nào được đánh dấu sẵn. Chọn riêng những mục muốn xóa,
bấm **Xóa mục đã chọn** rồi xác nhận. Bản đang sử dụng, bản trước để khôi phục,
bản đang chạy hoặc đang chuẩn bị, liên kết thư mục, Kokoro, `data` và các bản
có runtime/model hoặc nội dung không nhận diện được đều được bảo vệ.
Không tự xóa các thư mục bằng tay nếu không biết chính xác vai trò.

## Mã nguồn, bộ cài và kiểm thử

- Mã giao diện và các bộ máy: payload/app/
- Mã bộ cài và build: installer/
- Kiểm thử: tests/, quy trình Windows: .github/workflows/

Không lưu giọng cá nhân, file WAV, lịch sử, mật khẩu hoặc model-cache trong repo.
Xem LICENSE và thư mục payload/app/licenses/ cho điều khoản của Soft Việt và
thành phần bên thứ ba. Bản chính thức được cung cấp miễn phí sử dụng; phần mã
riêng của Soft Việt Digital chưa được cấp phép mã nguồn mở.

## Ghi công

- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS)
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)

Đây là ứng dụng độc lập, không phải giao diện chính thức của các tác giả mô hình.

**Soft Việt Digital** • [softviet.vn](https://softviet.vn) • Zalo 0972.555.414
