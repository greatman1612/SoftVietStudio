# Nhật ký phiên bản

## 2.6.4 — 29/12/2026 (hotfix bộ cài Windows)

- Thay cơ chế gọi bộ cài MSI/EXE Python bằng ZIP CPython 3.13.17 x64 đầy đủ chính thức, khóa SHA-256. Không phụ thuộc registry, Python hệ thống hay thư mục cài trước.
- Xác minh Python, Tcl/Tk, venv và pip; xác minh venv mới thực sự dùng runtime riêng. Nhật ký ghi rõ mã lỗi và stderr nếu không chạy được.
- Giữ môi trường bản đang dùng và thư mục data, chỉ kích hoạt sau kiểm thử như trước. Không gỡ Python hệ thống, không thay đổi PATH; không yêu cầu chuyển CPU/GPU vì lỗi Python.
- Thêm kiểm thử ZIP thật trên thư mục có dấu và không dấu, ZIP sai hash và bảo toàn cấu hình Python hệ thống.

## 2.6.3 — 28/12/2026

- Kiểm tra bản phát hành mới từ GitHub khi mở, tùy chọn tắt, thông báo và mở trang phát hành thủ công.
- 2.6.2: dialog Giới thiệu, Donate tự nguyện với QR tác giả.
- 2.6.1: giao diện dark/light, thanh thao tác cố định, lọc giọng, xem trước TXT.
- 2.6.0: nhập TXT tới 2 triệu ký tự, checkpoint, ghép một WAV/FLAC; giữ lịch sử và thư viện.
- Bộ cài Windows/macOS được đồng bộ phiên bản, nguồn và manifest.

## 2.5.3 — 27/12/2026

- Thanh tiến trình toàn ứng dụng, đo từ các đoạn đã xử lý; hiển thị số đoạn, thời gian đã chạy và thời gian còn lại ước tính.
- Tách các trạng thái chuẩn bị, tạo âm thanh, lưu WAV, ghi lịch sử; 100% chỉ khi hoàn tất. Hủy/lỗi không giả báo thành công.
- Tùy chọn thư mục xuất và WAV, WAV+TXT, WAV+TXT+JSON; giữ lịch sử cũ, thư viện và dữ liệu cục bộ.
- Giữ cơ chế shortcut Unicode và nâng cấp theo thư mục phiên bản riêng, không ghi đè bản đang dùng.
- Kiểm thử hồi quy Windows và macOS, bổ sung kiểm thử trạng thái tiến trình và xuất dữ liệu.

## 2.5.2 — 27/12/2026

- Tạo văn bản tối đa 100.000 ký tự theo đoạn, ghép một WAV duy nhất; hủy giữa các đoạn.

## 2.5.1 – 27/12/2026

- Phục hồi tệp model thiếu/hỏng chỉ trong bước chuẩn bị trực tuyến: kiểm tra revision và SHA-256, cách ly lỗi; chế độ offline vẫn không truy cập mạng.
- Bảo trì phiên bản cũ theo lựa chọn và xác nhận riêng; giữ bản hiện hành, bản dự phòng, Kokoro được tham chiếu và dữ liệu người dùng.
- Phục hồi giao dịch chưa tạo journal khi `transaction.id` thiếu/rỗng/sai định dạng; không bỏ qua journal đã tạo nhưng hỏng.
- Đọc cấu hình Kokoro an toàn kể cả JSON sai kiểu; khôi phục từng trường hợp lệ.
- CI macOS chạy khi mã dùng chung thay đổi và khi push main; bổ sung fixture bảo trì Windows/macOS và kiểm thử hồi quy.
- Đồng bộ hướng dẫn, thương hiệu, đường dẫn tải; lưu bản Windows 2.4.1 vào Releases riêng không đánh dấu latest.

## 2.5.0 – 27/12/2026

- Tách cài đặt tiếng Anh tùy chọn khỏi phần tiếng Việt; báo cảnh báo riêng nếu Kokoro không chuẩn bị hoặc kiểm thử thành công.
- Nâng cấp theo thư mục phiên bản riêng; không ghi đè venv đang dùng, chỉ kích hoạt bản mới khi qua kiểm thử; lưu trạng thái phục hồi giao dịch.
- Auto GPU → CPU tạo môi trường CPU sạch thay vì tái sử dụng venv GPU lỗi.
- Khóa dependency Windows CPython 3.13 x64 cho CPU/GPU bằng URL wheel và SHA-256; ghim revision và SHA-256 tệp mô hình VieNeu/MOSS.
- Worker Kokoro chạy nền theo nhu cầu, tái sử dụng model, tự khôi phục khi kết nối lỗi, thoát khi nhàn rỗi; không chuyển văn bản qua mạng.
- Tách giao diện thành các mô-đun, giữ nguyên các chức năng hiện có; lưu thông tin tốc độ trong lịch sử với schema tương thích ngược.
- Thêm kiểm thử Python, tự kiểm tra giao dịch cài đặt, workflow Windows và thủ tục smoke test thực tế.
- Chuẩn hóa giấy phép phần mã riêng Soft Việt và giữ giấy phép/ghi công của các thành phần bên thứ ba.
- Hướng dẫn tải từ GitHub Releases; không tiếp tục sử dụng bộ cài 2.4.0 đã lỗi.

## 2.4.2 – 27/12/2026

- Điều chỉnh tốc độ 0,65x–1,50x trên các giọng tiếng Việt, Anh, clone và thư viện.
- Áp dụng cho nghe thử và WAV; giữ cao độ tiếng Việt bằng WSOLA.

## 2.4.1 – 27/12/2026

- Sửa lỗi cài đặt do Pillow 12.4.0 không có trên PyPI; chuyển sang 12.3.0.
- Không dùng bộ cài 2.4.0.

## 2.4.0

- Thay nhận diện Soft Việt Studio và thông tin liên hệ.
