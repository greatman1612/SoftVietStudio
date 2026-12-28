# Soft Việt Studio 2.6.1 — Design System
- Mục tiêu: tạo audio tiếng Việt/Anh, clone và TXT dài với ít thao tác, không đổi engine.
- Phong cách: premium studio, nền navy, bề mặt phân cấp, accent emerald, giữ nguyên logo Soft Việt; light/dark lưu độc lập tại studio-ui.json.
- Tokens chuẩn: PALETTES trong vieneu_studio_ui_layout.py. Segoe UI 9–22pt; 4–14px spacing; accent riêng cho CTA và trạng thái tiến trình; focus có viền.
- Hành trình: chọn giọng → soạn hoặc mở TXT → xuất audio; thanh thao tác luôn hiện, tiến trình trên toàn bộ tab.
- TXT: Ctrl+O, xem trước 2.400 ký tự, đếm trên toàn bộ tài liệu, chọn WAV/FLAC trong chế độ file, giữ nội dung soạn cũ khi bỏ TXT.
- Màn hình hẹp: vùng làm việc cuộn độc lập; thanh tạo audio không cuộn. Tab thư viện/lịch sử có empty state, số lượng, dòng xen kẽ.
- Không dùng animation giả tiến trình, không đưa thêm framework, không đổi dữ liệu hay chức năng clone.
- Kiểm định Windows bằng Tk fixture và ảnh PrintWindow; không chạy model thật/GPU do người dùng đã yêu cầu tránh nhiệt. macOS chưa kiểm thử thực tế.
