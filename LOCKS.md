# Ghi chú khóa thư viện và model (2.5.0)

Hai file payload/app/requirements-*.lock.txt dành riêng cho Windows AMD64,
CPython 3.13. Mỗi requirement chỉ đến một wheel cụ thể từ PyPI/PyTorch
và kèm SHA-256. Không dùng lock này trực tiếp trên Linux, macOS hoặc ARM64.

- CPU: 78 wheels; ONNX Runtime, không cài torch.
- GPU: 87 wheels; PyTorch 2.8.0+cu128 và torchaudio cùng phiên bản.
- Bộ cài bootstrap pip bằng wheel có SHA-256 riêng.
- Cài đặt bằng pip --only-binary=:all: --require-hashes -r <lock>,
  sau đó pip check. Không tắt kiểm tra hash để vượt lỗi cài đặt.

Manifest payload/app/vieneu-model-lock.json ghi SDK 3.8.7, revision bất biến
của model VieNeu và MOSS CPU/GPU, tên tệp, kích thước, SHA-256 và thông tin
metadata upstream. Runtime xác nhận đường dẫn snapshot và mã băm mỗi lần
nạp; không dựa vào refs/main. Kokoro dùng bộ runtime/model đã khóa và xác
minh riêng trong kokoro_engine.py.

Khi nâng cấp dependency/model: tạo lock mới trong môi trường Windows x64
sạch, kiểm tra mọi dependency gián tiếp và hash từ artifact chính thức, dùng
pip check, thử CPU không torch, GPU tương thích CUDA, model thực tế offline
và clone bằng mẫu tạo từ preset công khai. Cần cập nhật các lock, manifest
payload, test và số phiên bản cùng nhau, không chỉ sửa pin riêng lẻ.
Không commit model, venv, token, dữ liệu hoặc nhật ký riêng của khách hàng.
