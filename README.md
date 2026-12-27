# Soft Việt Studio 2.4.1

**Soft Việt Digital – chuyên cung cấp giải pháp số và chuyển đổi số cho doanh nghiệp.**

Soft Việt Studio là giao diện Windows độc lập do Soft Việt Digital tùy chỉnh để tạo giọng đọc AI cục bộ. Công cụ sử dụng VieNeu-TTS v3 Turbo cho tiếng Việt và Kokoro-82M cho tiếng Anh. Sau khi tải các thành phần cần thiết, có thể tạo WAV offline, không cần tài khoản hoặc API key.

## Tải bộ cài

> **Khuyến nghị: dùng bản 2.4.1.** Bản này sửa lỗi cài đặt do ghim Pillow 12.4.0 (phiên bản không tồn tại trên PyPI) thành 12.3.0 cho cả CPU và GPU. Nếu bản 2.4.0 đã cài dở, đóng bộ cài cũ rồi chọn lại thư mục cài cũ trong EXE 2.4.1; không cần xóa dữ liệu. Giao diện Soft Việt Studio 2.4 và 63 lựa chọn giọng không thay đổi. **Không dùng bộ cài 2.4.0.**

- **[SoftViet-Studio-2.4.1-Hotfix.zip](https://github.com/greatman1612/SoftVietStudio/raw/refs/heads/main/download/SoftViet-Studio-2.4.1-Hotfix.zip)** — bộ cài EXE và tài liệu hướng dẫn.
- [Hướng dẫn cài đặt](HUONG-DAN.md)
- [SHA-256 của bản tải](download/SHA256SUMS.txt)

Giải nén ZIP, đọc hướng dẫn, chạy EXE để kiểm tra máy và chọn Tự động / CPU / GPU. Internet chỉ cần trong lần cài đặt hoặc tải bổ sung mô hình. Tệp EXE hiện chưa ký chứng thư mã; nếu Windows cảnh báo, xác minh nguồn và hash trước khi quyết định chạy. Không vô hiệu hóa bảo mật.

## Tính năng
- 25 giọng Việt gốc + 6 giọng trẻ em mô phỏng (Bắc, Trung, Nam).
- 28 giọng Anh-Mỹ/Anh-Anh + 4 giọng trẻ em mô phỏng khi cài Kokoro.
- Bộ lọc giọng, nghe thử, lịch sử, thư viện mẫu được phép, tự lưu giọng gần nhất.
- Tạo WAV Việt 48 kHz, Anh 24 kHz; chế độ tiếng Anh chạy CPU, giọng clone sử dụng VieNeu.
- Dữ liệu và giọng cá nhân lưu trên thiết bị; không kèm mẫu giọng cá nhân trong repo.
- Giọng trẻ em là giọng nhân vật tổng hợp từ preset, không phải giọng trẻ em thật.

## Cấu hình
Windows 10/11 x64 (AMD64), RAM khoảng 8 GB tối thiểu và 16 GB khuyến nghị; CPU Core i5/Ryzen 5 trở lên. Trống tối thiểu 8 GiB cho CPU hoặc 20 GiB cho GPU, cộng 2 GiB nếu cài tiếng Anh. GPU NVIDIA 6 GiB VRAM và driver tương thích CUDA 12.8 (bộ cài yêu cầu >= 570.65). Máy không có GPU vẫn có thể dùng CPU. Thời gian tạo giọng phụ thuộc cấu hình. Windows ARM64 chưa được hỗ trợ.

## Mã nguồn và giấy phép
Giao diện độc lập và bộ cài Soft Việt Digital; không phải ứng dụng chính thức của các tác giả mô hình. Mã nguồn và công cụ build được cung cấp trong `payload/app` và `installer`. Model/runtime tải từ nguồn chính thức, không đóng gói trong ZIP. Thông tin ghi công và giấy phép của thành phần bên thứ ba nằm trong `payload/app/licenses`. 

- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS)
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M)
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)

## Liên hệ
- Website: [softviet.vn](https://softviet.vn)
- Zalo: 0972.555.414

