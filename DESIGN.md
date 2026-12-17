# Design token AutoSkill

`Rhea` trong `auto_skill.py` là nguồn chính cho màu, kiểu chữ
và kích thước các điều khiển. Thay đổi ở đó thay vì gán lại trong từng màn hình.

## Kiểu chữ

Font mặc định là Segoe UI. Tk nhận cỡ chữ theo point (pt).

| Vai trò | Token | Cỡ chữ |
| --- | --- | ---: |
| Chú thích, tiêu đề cột | `CAPTION_FONT`, `CAPTION_STRONG_FONT` | 8 pt |
| Điều khiển, nhãn nhỏ | `CONTROL_FONT`, `CONTROL_STRONG_FONT` | 9 pt |
| Nội dung, đề mục và tab | `BODY_FONT`, `SECTION_FONT`, `TAB_FONT` | 10 pt |
| Tiêu đề hộp thoại | `DIALOG_TITLE_FONT` | 11 pt |
| Tiêu đề trang Giới thiệu | `ABOUT_TITLE_FONT` | 14 pt |

## Chiều cao điều khiển

| Điều khiển | Token | Mốc ở 96 DPI |
| --- | --- | ---: |
| Điều khiển thông thường | `CONTROL_HEIGHT` | 24 px |
| Tab | `TAB_HEIGHT` | 26 px |
| Bắt đầu và Dừng ngay | `MAIN_ACTION_HEIGHT` | 30 px |

`Rhea.tab_padding()` tính đệm theo DPI và chiều cao chữ để tab
vẫn đọc được khi tăng tỷ lệ hiển thị. Tab đang chọn và chưa chọn có cùng chiều cao.

## Bề mặt

Ba tab, chân cửa sổ và trạng thái dùng chung nền `BACKGROUND`.
Dùng tiêu đề và khoảng cách để phân nhóm, không dùng thẻ nền lồng nhau.
Giữ nền riêng cho điều khiển, tab đang chọn và hộp thoại.

## Căn lề điều khiển

Màn hình chính dùng chung mép trái cho bảng kỹ năng, trạng thái
và hàng nút chính. Tiêu đề cột bám theo mép trái ô bên dưới. Ô chọn, ô nhập
và nút Xóa trong cùng một hàng dùng cùng token chiều cao điều khiển.

Tab nằm sát đầu vùng nội dung. Phiên bản và nút đổi ngôn ngữ căn phải
trên cùng hàng với nút Dừng ngay, bên dưới thanh trạng thái.
