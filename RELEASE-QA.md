# Kết quả kiểm thử 2.5.0

## Đã kiểm thử trên Windows x64 trước phát hành

- 30 kiểm thử discovery: 28 đạt, 2 kiểm thử Kokoro thật được tách riêng.
  Khi chạy với các model Kokoro đã cài, 6/6 kiểm thử worker đạt.
- 12 kịch bản transaction installer đạt, gồm 3 lần nâng cấp liên tiếp,
  ghi trạng thái thất bại, hủy, khôi phục sau gián đoạn, shortcut Unicode,
  cài tiếng Anh lỗi nhưng vẫn kích hoạt tiếng Việt, tránh ghi đè shortcut
  không thuộc bản cài. Đây là fixture mô phỏng lỗi trong installer thật.
- 22/22 tệp payload giải nén từ EXE khớp SHA-256.
- CPU cài sạch 78 wheel theo hash với pip check đạt, không có torch;
  tạo giọng preset và clone offline, WAV 48 kHz.
- GPU 87 wheel kiểm tra khóa bằng pip dry-run/hashes, chạy thực tế model
  đã ghim trên CUDA với runtime GPU đang có; preset và clone offline đạt.
  Chưa cài lại toàn bộ GPU từ đầu trên một máy sạch khác.
- Kokoro: US/UK, giọng trẻ em mô phỏng, tốc độ 0,65x–1,50x, tái sử dụng
  tiến trình, khi tiến trình chết tự tạo lại, đóng ứng dụng và idle.
  Trong phép đo tham khảo cùng máy: lượt US đầu 8,008s, lượt tiếp 2,324s;
  hiệu suất phụ thuộc văn bản và cấu hình.
- Dữ liệu mẫu được tự sinh từ preset, không dùng WAV hoặc clone cá nhân.
  Test chặn kết nối Python trong quá trình sinh âm thanh offline.

## Giới hạn

Không chứng nhận tương thích mọi máy Windows hoặc card GPU. Bộ cài chưa
ký chứng thư số thương mại. Kiểm thử GitHub Actions cung cấp lớp kiểm
tra bổ sung; không thay thế nghiệm thu trên thiết bị khách hàng.
