# Kiểm thử Soft Việt Studio 2.5.1

## Kiểm thử tự động

GitHub Actions: `.github/workflows/windows.yml`. Mỗi push vào main và pull request chạy trên Windows Server 2022, Python 3.13 x64, trong venv mới:

1. Cài đúng các wheel CPU đã chốt URL/phiên bản/SHA-256; không cho source distribution, kiểm tra pip check, xác nhận không có torch.
2. Chạy toàn bộ unittest phát hiện qua `tests/test_*.py` (mock giọng và tiếng Anh, DSP, dữ liệu, giao diện Tkinter) không tải model.
3. Biên dịch installer, kiểm tra tài nguyên đóng gói, tự kiểm tra giải nén, kiểm tra transaction/rollback trong thư mục tạm; chỉ lưu EXE CI chưa ký số, không public release.
4. Không chạy máy GPU tự quản lý cho pull request. Các phép thử model thật được lựa chọn riêng từ Run workflow, không mặc định tải nhiều GB model trên mỗi PR.

## Chạy nhanh trên Windows (PowerShell)

Từ thư mục gốc dự án:

```powershell
py -3.13 -m venv .venv-qa
$py = ".\.venv-qa\Scripts\python.exe"
& $py -m pip install --no-cache-dir --disable-pip-version-check --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r payload/app/requirements-cpu.lock.txt
& $py -m pip check
& $py -c "import importlib.util; assert importlib.util.find_spec('torch') is None"
& $py -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

Chạy riêng:

```powershell
& $py -X utf8 -m unittest discover -s tests -p "test_speed.py" -v
& $py -X utf8 -m unittest discover -s tests -p "test_backend.py" -v
& $py -X utf8 -m unittest discover -s tests -p "test_gui_25.py" -v
& $py -X utf8 -m unittest discover -s tests -p "test_kokoro_worker.py" -v
```

Mẫu kiểm thử giọng điệu chỉ là metadata tên/loại/vùng/phong cách trích từ file danh mục preset SDK VieNeu TTS v3 Turbo chính thức đã pin. Không chứa mẫu giọng, mã giọng, vector embedding hoặc dữ liệu khách hàng. Các mẫu WAV kiểm thử được tự sinh (sóng sin hoặc giọng chính thức từ preset khi chạy real-test). Kiểm thử thư viện clone luôn dùng mẫu thử tự sinh với consent=True; không lưu vào thư viện người dùng.

## Tự kiểm tra installer (không cài vào hệ thống)

Đảm bảo Python 3.13 x64 trong PATH và Framework64 C# compiler có sẵn. Từ gốc:

```powershell
.\installer\build.ps1
$exe = (Get-Item .\dist\SoftViet-Studio-Setup-2.5.1.exe).FullName
$qa = Join-Path $env:TEMP ("softviet-extract-"+[guid]::NewGuid().ToString("N"))
$p = Start-Process -FilePath $exe -ArgumentList ('--self-test "' + $qa + '"') -WindowStyle Hidden -Wait -PassThru
$p.ExitCode
Get-Content "$qa\self-test.txt"
$txn = Join-Path $env:TEMP ("softviet-transaction-"+[guid]::NewGuid().ToString("N"))
$p = Start-Process -FilePath $exe -ArgumentList ('--transaction-self-test "'+$txn+'"') -WindowStyle Hidden -Wait -PassThru
$p.ExitCode
Get-ChildItem $txn -Filter '*.txt' | Get-Content
```

ExitCode 0 là đạt. Tự kiểm tra transaction dùng dữ liệu giả trong thư mục tạm và không thay đổi Windows shortcut, cấu hình đang cài hoặc bản Studio hiện có.

## Real-test CPU tiếng Việt

Cần Internet ở bước prepare (model chính thức pin hash), sau đó chạy mô hình với cache cục bộ, chặn kết nối Python trong real-test, không yêu cầu cài torch.

```powershell
$data = Join-Path $env:TEMP ("softviet-cpu-model-"+[guid]::NewGuid().ToString("N"))
& $py -u payload/app/vieneu_studio.py --prepare --device cpu --data-dir $data
& $py -u tests/test_real.py cpu $data
```

Kiểm thử tạo WAV thật, waveform thời lượng 0.65x–1.50x, preview nhanh/chậm và clone từ preset chính thức. Cả giá trị tốc độ đọc và thời lượng phải được truy vấn lại từ SQLite History, không chỉ giá trị trả về.

## Real-test tiếng Anh

```powershell
$eng = Join-Path $env:TEMP ("softviet-english-model-"+[guid]::NewGuid().ToString("N"))
& $py -u payload/app/vieneu_studio.py --prepare-english --data-dir $eng
& $py -u payload/app/vieneu_studio.py --smoke-english --data-dir $eng
$env:KOKORO_TEST_ACTUAL=$eng
$env:KOKORO_DATA_DIR=$eng
& $py -m unittest discover -s tests -p "test_kokoro_worker.py" -v
Remove-Item Env:KOKORO_TEST_ACTUAL
Remove-Item Env:KOKORO_DATA_DIR
```

## Real-test CUDA

Dùng môi trường ảo khác, yêu cầu card NVIDIA, driver CUDA tương thích, Windows x64 và Python 3.13. Kiểm tra nvidia-smi. Không cài lock GPU chồng vào môi trường CPU.

```powershell
py -3.13 -m venv .venv-gpu-qa
$gpu = ".\.venv-gpu-qa\Scripts\python.exe"
& $gpu -m pip install --no-cache-dir --disable-pip-version-check --index-url https://pypi.org/simple --only-binary=:all: --require-hashes -r payload/app/requirements-gpu.lock.txt
& $gpu -m pip check
& $gpu -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name())"
$data = Join-Path $env:TEMP ("softviet-gpu-model-"+[guid]::NewGuid().ToString("N"))
& $gpu -u payload/app/vieneu_studio.py --prepare --device gpu --data-dir $data
& $gpu -u tests/test_real.py gpu $data
```

Trong GitHub Actions, job GPU chỉ chạy nếu chọn real_gpu từ nhánh main, trên runner do chủ dự án quản lý với nhãn self-hosted, Windows, X64, nvidia-cuda. Nếu không có runner phù hợp thì job không thực hiện; không coi đó là kiểm thử GPU đạt. Kiểm thử cục bộ và GitHub-hosted là hai kết quả riêng, không được tuyên bố GitHub Actions xanh trước khi workflow chạy trên repo.

## Giới hạn

Kiểm thử mock không chứng minh chất lượng giọng tự nhiên, tốc độ GPU, máy người dùng cụ thể, tương thích tất cả driver hay ký số installer. Test offline chặn Python socket và bắt buộc cache mode, không tương đương thử nghiệm ngắt Internet toàn máy. EXE CI chưa được ký chứng thư thương mại. Kiểm thử transaction không cài thật toàn bộ qua giao diện Windows; kiểm thử tải model thực tế là job tách riêng có lựa chọn.

Các fixture 2.5.1 bổ sung: `test_model_repair.py` (model hỏng, offline, lỗi tải và đường dẫn), `test_kokoro_preferences.py` (JSON sai hình dạng), recovery transaction chưa có ID hợp lệ và an toàn dọn phiên bản. macOS kiểm thử bảo trì với `python macos/test_maintenance.py` trong CI.
