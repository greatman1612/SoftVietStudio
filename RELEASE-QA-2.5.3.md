# Kiểm thử 2.5.3 trước khi phát hành

- 87 bài kiểm thử Python trên Windows: 85 thành công; 2 kiểm thử phụ thuộc model thật được thực hiện riêng.
- Kiểm thử GPU VieNeu thực tế trên bản lõi đã tích hợp: 4.965 ký tự, 3 đoạn, WAV 48 kHz dài 295,1 giây; tiến độ 0–31–63–99–100%. Kokoro CPU: 2.240 ký tự, 2 đoạn, WAV 24 kHz dài 119,6 giây; tiến độ 0–47–100%. File mở và có tín hiệu âm thanh; dữ liệu kiểm thử riêng.
- Kiểm thử chặn bước lưu bên ngoài: tiến trình duy trì 99%, chỉ lên 100% khi hoàn tất; hủy và lỗi không hiển thị thành công.
- Bộ cài Windows tự kiểm tra: 22 file payload, các fixture giao dịch nâng cấp, shortcut Unicode, hoàn tác, bảo vệ dữ liệu và tùy chọn tiếng Anh đạt. Kiểm thử không thay thế thử trên thiết bị khách hàng.
- Chuẩn bị payload macOS đã kiểm tra; nghiệm thu bản DMG còn phụ thuộc kết quả CI native Apple Silicon và Intel trên cùng mã nguồn.
- Không phân phối dữ liệu riêng, model/cache hoặc giọng clone cá nhân. Windows chưa ký mã thương mại; macOS chưa notarize.
