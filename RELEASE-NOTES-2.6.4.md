# Soft Việt Studio 2.6.4 – Windows installer hotfix

Sửa lỗi **Không khởi chạy được Python đã cài** khi cập nhật phiên bản 2.6.3 trên máy Windows đã từng cài Python/Studio. Bộ cài mới dùng [ZIP CPython 3.13.17 x64 chính thức](https://www.python.org/ftp/python/3.13.17/windows-3.13.17.json) thay vì gọi bộ cài Python MSI; không tác động Python hệ thống hoặc PATH. Gói được ghim SHA-256 và được kiểm tra Tcl/Tk, pip, venv trước khi cài mô hình.

Đóng Studio, sao lưu `data`, chạy bộ cài mới đã xác minh SHA-256, chọn thư mục cài cũ. Không cần gỡ bản cũ, không tắt bảo mật Windows. Tiếng Anh vẫn tùy chọn. Người dùng macOS giữ các chức năng hiện có; bản sửa lỗi này tập trung vào bộ cài Windows.

Không gửi WAV/thư viện giọng riêng khi báo lỗi; chỉ gửi nhật ký setup mới cùng thông tin cấu hình.
