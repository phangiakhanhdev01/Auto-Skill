# Phát hành Auto Skill trên Windows

## Chuyển từ preview sang stable

Preview `v1.1.5-preview.1` chỉ kiểm tra kênh preview. Nó không tự cài bản stable, kể cả khi hai bản cùng hiển thị 1.1.5.

1. Thoát hẳn cả hai bản. Sao lưu riêng từng thư mục nếu có: `%APPDATA%\AutoSkill-UpdatePreview` (preview công khai) và `%APPDATA%\DiabloSkillController` (stable). Nếu từng dùng bản xem thử giao diện 30 px trên máy, sao lưu thêm `%APPDATA%\AutoSkill-UIReview30` nếu có. Giữ nguyên cả `profiles.json` và `settings.json` trong mỗi bản sao.
1. Khi bản stable đã phát hành, tải đúng **AutoSkill.exe** từ [GitHub Releases của dự án](https://github.com/phangiakhanhdev01/Auto-Skill/releases), đối chiếu SHA-256 trong ghi chú phát hành và đặt ở thư mục riêng mà tài khoản có quyền ghi. Không chạy cả hai bản cùng lúc.
1. Mở stable để kiểm tra phiên bản và hồ sơ. Hồ sơ stable cũ vẫn ở vị trí cũ; hồ sơ chỉ có ở preview sẽ không tự xuất hiện. Nếu cần giữ thiết lập từ cả hai bản, ghi lại cấu hình ở preview rồi tạo hồ sơ tương ứng trong stable. Không chép đè một bộ JSON lên bộ kia để “gộp” hồ sơ.

## Kiểm tra trước khi phát hành

1. Kiểm tra đúng SHA commit trên `main` và cả hai job của **Windows CI** đã thành công. Tải artifact `AutoSkill-windows-x64-<commit>-<lần chạy>` của chính lượt chạy đó; artifact được giữ 14 ngày. Nếu đã hết hạn, chạy lại trên đúng commit và kiểm tra lại chính tệp mới. CI không tự tạo tag hay GitHub Release.
1. Giải nén artifact và so sánh hash của **EXE** với cả `AutoSkill.exe.sha256` và dòng `AutoSkill.exe SHA-256` trong log của bước **Verify EXE metadata**. Không dùng hash của tệp ZIP hoặc một bản build lại trên máy khác.

```powershell
$expected = ((Get-Content -LiteralPath .\AutoSkill.exe.sha256 -Raw).Trim() -split '\s+')[0]
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath .\AutoSkill.exe).Hash
if ($expected -notmatch '^[a-fA-F0-9]{64}$' -or $actual -ne $expected) { throw 'Sai SHA-256' }
$actual
```

1. Trên máy Windows sạch hoặc máy ảo mới, dùng tài khoản thường, thư mục có quyền ghi và dữ liệu thử. Mở đúng EXE vừa đối chiếu; kiểm tra phiên bản, giao diện và đổi ngôn ngữ, tạo/lưu hồ sơ thử, thoát và mở lại để xác nhận hồ sơ còn nguyên. Không cần mở game. Ghi lại Windows, commit, lượt CI và SHA-256 của tệp đã thử.
1. Kiểm tra phím tắt toàn cục bằng một cửa sổ thử nghiệm vô hại hiển thị trạng thái phím, không mở game. Để cửa sổ thử ở phía trước trong lúc Auto Skill giữ một phím bổ trợ (ví dụ Shift). Nhấn tổ hợp **Dừng ngay** và xác nhận Auto Skill dừng, cửa sổ thử nhận được lần nhả phím, và không còn phím nào bị giữ.
1. Nếu hỗ trợ nâng cấp từ bản stable cũ có updater, thử đường nâng cấp bằng một bản sao và hồ sơ giả lập trong môi trường thử: cài đúng tệp ứng viên, kiểm tra mở lại đúng phiên bản, hash của EXE sau cài và dữ liệu cũ. Nếu chưa có nguồn cấp thử cho đúng ứng viên hoặc chưa có bản stable cũ hỗ trợ, ghi rõ phần chưa kiểm chứng; không dùng kết quả của kênh preview làm bằng chứng, không phát hành chỉ để thử cập nhật.
1. Chỉ sau khi duyệt phát hành, dùng tag stable `vX.Y.Z` đúng với `VERSION` trên commit đã kiểm tra. Đính kèm **chính tệp AutoSkill.exe đã thử**, đúng tên, và ghi SHA-256 trong release notes. Kiểm tra lại tệp đính kèm trên bản nháp trước khi công bố, và đối chiếu hash của bản tải về sau khi công bố. Không thay bằng EXE preview, bản build lại hoặc cả ZIP artifact.
