# Quy trình phát triển Skill Controller bằng nhiều subagent

Dùng quy trình này khi sửa lỗi hoặc thêm tính năng. Đây là cách chia việc, không phải tính năng chạy trong Skill Controller.

## Vai trò

| Nhóm | Phụ trách | Bàn giao |
| --- | --- | --- |
| Điều phối và tích hợp | Chốt hành vi cần sửa, chia phạm vi, giữ bản gốc, tích hợp theo thứ tự | Danh sách yêu cầu, bản thay đổi cuối và kết quả kiểm tra |
| Điều khiển | Vòng chạy, phím tắt lúc chạy, dừng và nhả phím | Bản sửa và test dùng đồng hồ, đầu vào giả lập |
| Dữ liệu | Cài đặt, hồ sơ, dữ liệu cũ và khôi phục | Bản sửa và test bằng thư mục tạm; không ghi đè dữ liệu không đọc được |
| Đóng gói | Script build, phiên bản, nội dung gói | Kiểm tra từ bản sao sạch và ghi rõ có đóng gói thật hay không |
| Kiểm thử độc lập | Đọc bản sửa tích hợp, chạy hồi quy và kiểm tra tác động chéo | Số bài đạt, lỗi, bài bỏ qua và những gì chưa thử |

## Cách chạy một lượt

1. Ghi mỗi lỗi theo mẫu: điều kiện, hành vi hiện tại, hành vi đúng và phép thử.
2. Chụp mã gốc. Khi nhiều nhóm sửa cùng một tệp, mỗi nhóm dùng một bản sao riêng và nộp diff; không để các nhóm ghi cùng nhau. Nếu mã gốc đổi trong lúc làm, đối chiếu trước khi tích hợp.
3. Với lỗi hành vi, viết test tái hiện trước, xác nhận test thất bại vì đúng lỗi, rồi sửa tối thiểu. Đầu vào Windows dùng giả lập; hồ sơ và cài đặt dùng dữ liệu mẫu. Không chạy game hoặc ghi dữ liệu thật trong bài tự động.
4. Tích hợp từng diff và nhờ nhóm kiểm thử đánh giá bản tổng hợp. Chạy `python -m unittest discover -s tests -v` trong bản sao, chặn các lệnh gửi phím thật và kiểm tra danh sách test bị bỏ qua. Chỉ dùng kết quả build thật để kết luận gói chạy được.
5. Bàn giao tệp đã đổi, số bài test và giới hạn. Không tự đổi phiên bản, phát hành hoặc thay thế bản cài/bản EXE người dùng đang dùng.

## Mẫu giao việc

- Phạm vi tệp và hành vi cần giữ:
- Tiêu chí đạt:
- Dữ liệu mẫu và kiểm tra an toàn:
- Bàn giao: diff, lệnh chạy, kết quả trước/sau và việc chưa xác minh.
