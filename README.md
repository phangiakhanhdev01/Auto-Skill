# Auto Skill

Tiện ích Windows gửi các phím kỹ năng đã chọn khi một cửa sổ của tệp EXE đã chọn đang ở phía trước.

**[Tải AutoSkill.exe cho Windows (bản ổn định mới nhất)](https://github.com/phangiakhanhdev01/Auto-Skill/releases/latest/download/AutoSkill.exe)**

## Phiên bản và release notes

Phiên bản hiện tại nằm trong [VERSION](VERSION). Mỗi lần phát hành, cập nhật file này và thêm mục tương ứng vào [CHANGELOG.md](CHANGELOG.md); `build.ps1` dùng cùng phiên bản cho giao diện và metadata của file EXE.

## Chạy ứng dụng

Yêu cầu Windows và Python 3.10 trở lên. Không cần cài thư viện ngoài.

```powershell
python auto_skill.py
```

## Build bản portable

Nếu đang dùng bản preview, xem [cách chuyển sang stable mà không ghi đè hồ sơ](docs/PHAT-HANH.md#chuyển-từ-preview-sang-stable).

Cần Windows, Python và PyInstaller. Nếu chưa cài PyInstaller, chạy `python -m pip install pyinstaller`. Nếu PowerShell chặn script, chỉ cho phép trong phiên hiện tại rồi build:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\build.ps1
```

File chạy độc lập được tạo tại `dist\AutoSkill.exe`; có thể chép file này sang thư mục khác. Cấu hình cá nhân vẫn lưu trong `%APPDATA%\DiabloSkillController`. Logo nguồn nằm ở `assets\auto_skill.svg`.

## Sử dụng

Nhấn **EN** hoặc **VI** ở bên phải hàng nút dưới cùng, cạnh số phiên bản, để chuyển ngôn ngữ. Lựa chọn được lưu và dùng lại ở lần chạy sau.

1. Chọn hồ sơ trên thanh **Profile** để nạp. **Lưu** ghi đè hồ sơ đang mở; menu **Tùy chọn** có **Tạo hồ sơ**, **Đổi tên**, **Lưu thành** và **Xóa hồ sơ**. Hồ sơ được lưu trong `%APPDATA%\DiabloSkillController\profiles.json`.
1. Dùng **Thêm ô** để thêm kỹ năng và **Xóa** ở cuối từng hàng để bỏ ô đó. Danh sách cuộn khi có nhiều ô.
1. Mỗi ô chọn một nhóm rồi chọn phím/nút. Có các nhóm chữ cái, số hàng trên, F1–F24, điều hướng, numpad, dấu câu và chuột trái/phải/giữa/X1/X2. Chọn **Bấm** để nhấn-thả hoặc **Giữ** để giữ đầu vào xuống.
1. Chế độ **Giữ** nhả phím/nút khi bạn dừng app hoặc khi cửa sổ game mất focus. Gán cooldown bằng giây; nhập `0` để dùng nhịp mặc định.
1. Đặt khoảng cách mặc định giữa các lần bấm, từ 100 đến 10000 mili giây. Kỹ năng có cooldown lớn hơn `0` sẽ lặp theo thời gian riêng; kỹ năng đặt `0` sẽ lặp theo khoảng cách mặc định.
1. Đặt khoảng nghỉ giữa các phím từ 20 đến 1000 ms. Giá trị mặc định 80 ms giúp game nhận từng lần nhấn; tăng giá trị nếu game còn bỏ sót phím.
1. Nhấn **Tự tính** để tính nhịp mặc định phù hợp với các ô đang bật, cooldown và khoảng nghỉ hiện tại. **Đặt lại mặc định** đưa hồ sơ đang mở và phím tắt toàn cục về mặc định sau khi xác nhận.
1. Trong **Cài đặt** → **Phím tắt toàn cục**, chọn tổ hợp cho **Bắt đầu / dừng** và **Dừng ngay**, rồi nhấn **Áp dụng phím tắt**. Mặc định là Ctrl+Alt+F6 và Ctrl+Alt+F7. Nếu một trong hai tổ hợp bị chiếm và chưa có cặp phím nào đăng ký thành công, **Bắt đầu** bị khóa. Chọn hai tổ hợp khác nhau chưa bị chiếm và áp dụng lại.
1. Nhấn **Bắt đầu**. Mỗi kỹ năng có lịch riêng; các phím đến hạn được gửi lần lượt với khoảng nghỉ đã đặt. Nút **Bắt đầu** chuyển thành **Dừng** khi ứng dụng đang chạy.
1. Nhấn **Dừng ngay** để dừng. Thiết lập được lưu trong thư mục cấu hình người dùng và dùng lại ở lần chạy sau. Không gán phím chức năng của **Dừng ngay** (mặc định F7) cho một ô kỹ năng đang bật. Nếu Windows không đăng ký được phím Dừng ngay cùng phím bổ trợ của ô kỹ năng (Shift, Ctrl, Alt hoặc Windows), ứng dụng sẽ không bắt đầu; hãy đổi phím Dừng ngay hoặc bỏ ô đang xung đột.

Bộ đếm hồi chiêu bắt đầu khi ứng dụng gửi phím; đây là thời gian do bạn nhập, không phải nhận diện trực tiếp trạng thái trong game. Nếu hồi chiêu thực tế thay đổi do trang bị, giảm hồi chiêu hoặc hiệu ứng khác, hãy điều chỉnh giá trị tương ứng. Mở game, bấm **Chọn game**, chọn cửa sổ game rồi bấm **Chọn**. Bấm **Làm mới** nếu game vừa mở. Nếu game chưa mở hoặc không hiện trong danh sách, dùng **Chọn tệp EXE** và chọn tệp chạy game, không phải trình khởi chạy. Auto Skill nhận diện đích theo đường dẫn EXE, không theo từng cửa sổ. Nếu mở nhiều cửa sổ từ cùng tệp EXE, cửa sổ nào ở phía trước cũng được tính là đích. Bạn có thể đổi game khi đã dừng. Nếu trò chơi chạy với quyền quản trị, hãy chạy ứng dụng cùng mức quyền. Hãy chỉ sử dụng theo các quy định áp dụng cho tài khoản và trò chơi của bạn.
