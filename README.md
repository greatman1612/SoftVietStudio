# Soft Việt Studio 2.5.0

**Soft Việt Digital · Giải pháp số và chuyển đổi số cho doanh nghiệp.**

Soft Việt Studio là giao diện Windows và macOS độc lập của Soft Việt Digital, sử dụng
VieNeu-TTS v3 Turbo cho tiếng Việt và Kokoro-82M cho tiếng Anh. Sau khi cài
thành công và tải mô hình, có thể tạo âm thanh ngay trên máy, không cần
tài khoản hay API key.

## Tải về

- [Bộ cài mới nhất trên GitHub Releases](https://github.com/greatman1612/SoftVietStudio/releases/latest)
- [Hướng dẫn cài đặt](HUONG-DAN.md)

Chỉ tải từ repo chính thức và xác minh SHA-256 đi kèm. Bộ cài chưa có chữ ký
mã thương mại; không vô hiệu hóa các tính năng bảo mật Windows. Không cài
bản 2.4.0 vì lỗi phụ thuộc đã được xác nhận.

## Bộ cài macOS

- [Tải DMG Soft Việt Studio 2.5.0](https://github.com/greatman1612/SoftVietStudio/releases/download/v2.5.0/SoftViet-Studio-2.5.0-macOS.dmg) · [SHA-256](https://github.com/greatman1612/SoftVietStudio/releases/download/v2.5.0/SHA256SUMS-macOS.txt)
- Apple Silicon và Intel; yêu cầu macOS 14+, kiểm thử cài sạch thực tế trên macOS 15 cả hai kiến trúc. Sử dụng CPU ONNX, Python riêng cục bộ; không cần Homebrew hoặc GPU.
- Kéo app vào Applications, mở và chọn cài đặt lần đầu. Sau khi tải model có thể dùng offline, gồm tiếng Việt, clone, tiếng Anh tùy chọn.
- Ứng dụng ký ad-hoc, chưa ký Apple Developer ID/notarized. Xác minh nguồn và SHA-256, không tắt bảo mật hệ điều hành.
- [Hướng dẫn macOS](macos/HUONG-DAN-MACOS.txt) · [Mã đóng gói](macos/README.md) · [CI macOS](https://github.com/greatman1612/SoftVietStudio/actions/runs/52053375496)
## Tính năng

- 25 giọng tiếng Việt gốc + 6 giọng trẻ em mô phỏng.
- Khi cài thành công Kokoro (tùy chọn): 28 giọng Anh-Mỹ/Anh-Anh + 4 giọng trẻ em
  mô phỏng, tổng cộng 63 lựa chọn từ hai bộ máy.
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
