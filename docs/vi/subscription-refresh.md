# Lịch làm mới đăng ký theo dõi tự động

> Bản dịch tiếng Việt của [../subscription-refresh.md](../subscription-refresh.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn.

Chế độ tự động (`SUBSCRIBE_MODE=spider`) mỗi phút kiểm tra một lần trang nguồn đã đến hạn chưa, chỉ thu thập trang chủ của trang nguồn đến hạn. Quét mỗi phút không phải truy cập trang nguồn mỗi phút; khi không có đăng ký theo dõi tìm kiếm được, tất cả tạm dừng hoặc chưa bắt đầu, không thu thập trang nguồn mặc định.

## Phân bổ thời gian

Mỗi trang nguồn mỗi ngày được phân bổ 36 lát thời gian, tính theo múi giờ cấu hình hệ thống:

| Khung giờ | Số lát thời gian | Cách phân bổ |
| --- | ---: | --- |
| 07:00–23:00 | 32 | Mỗi lát 30 phút, so le yêu cầu trong lát |
| 23:00–07:00 hôm sau | 4 | Mỗi lát khoảng 2 giờ, so le yêu cầu trong lát |

Thời gian yêu cầu lấy trong phạm vi 40% giữa mỗi lát. Khoảng kế hoạch ban ngày là 18–42 phút; truy cập thực tế vẫn giữ khoảng cách ít nhất 20 phút. Khoảng kế hoạch dài nhất của ngày lịch 24 giờ thông thường khoảng 168 phút, bao phủ ban đêm; ngày chuyển giờ mùa hè chia đều ban đêm theo thời gian thật. Trang nguồn, ngày và thể hiện dùng độ lệch khác nhau, khởi động lại không rút thăm lại. Lần đầu bật hoặc thêm trang nguồn mới so le kiểm tra đầu tiên trong năm phút, lần kiểm tra bù đầu tiên có thể nhiều hơn một lần so với lát thời gian phân bổ hôm đó. Quét phút thông thường tối đa thêm một phút độ trễ đánh thức; xếp hàng nhóm luồng, giới hạn lưu lượng trang nguồn và thời gian thu thập cũng làm chậm hoàn thành thực tế.

Mỗi lần vẫn thu thập theo phạm vi phân trang gốc: trang chủ thông thường tối đa hai trang; khi có đăng ký theo dõi nhạc và trang nguồn có lối vào nhạc độc lập, lối vào đó tối đa thu thập thêm hai trang. 36 lát thời gian là số lần làm mới, không hiểu thành 36 yêu cầu HTTP.

## Đồng thời, giới hạn lưu lượng và khôi phục

Làm mới tự động dùng nhóm luồng dùng chung hiện có, tối đa xử lý đồng thời hai trang nguồn, cùng một trang nguồn luôn loại trừ lẫn nhau trước khi công việc thật thoát. Thu thập và nhận diện media không giữ khóa toàn bộ bộ đệm tài nguyên; khi ghi khóa ngắn, đọc lại và hợp nhất trang nguồn hiện tại, giữ ghi của trang nguồn khác và kết quả nhận diện sửa thủ công trong thời gian đó. Trang nguồn khỏe sau khi hoàn thành có thể khớp đăng ký theo dõi trước từ ứng viên dùng chung của mọi trang nguồn hợp lệ. Kết quả đầu tiên khớp ngay, kết quả trang nguồn trong năm phút sau hợp nhất xử lý, tránh mỗi trang nguồn hoàn thành lại quét lặp mọi đăng ký theo dõi. Dấu chờ khớp lưu cùng bộ đếm kết quả an toàn của trang nguồn, cửa sổ hợp nhất qua khởi động lại cũng không mất.

Khi tác vụ vẫn đang chạy, mỗi 30 giây hoặc mỗi lần trang nguồn hoàn thành tiếp tục kiểm tra công việc đến hạn. Bỏ lỡ nhiều lát thời gian chỉ hợp nhất một cơ hội, không gửi bù yêu cầu lịch sử trong thời gian tắt máy. Giữa các lần truy cập thực tế cách nhau ít nhất 20 phút; thất bại giãn cách theo trang nguồn, tối đa hai giờ, thời gian làm nguội dài hơn trang nguồn trả về tiếp tục có hiệu lực. Hoãn giới hạn lưu lượng chưa gửi yêu cầu không tiêu hao lát thời gian, trang trống thành công xóa bộ đếm thất bại. Mọi yêu cầu vẫn qua lối vào giới hạn lưu lượng dùng chung gốc của trang nguồn.

Bộ đệm lịch `__subscribe_refresh_schedule__` lưu muối ngẫu nhiên thể hiện, lát thời gian trang nguồn, bộ đếm thất bại và kết quả cùng dấu khớp chưa hoàn thành, không lưu thông tin xác thực, nội dung tài nguyên hoặc luồng. Nạp nóng và khởi động lại dùng tiếp các dữ kiện này; khớp sau thu thập thất bại có thể tiếp tục khớp từ bộ đệm tài nguyên. Lịch không phải hàng đợi tải xuống, cũng không cung cấp thuê liên tiến trình; khi mất điện cứng, dữ kiện thu thập chưa lưu có thể kiểm tra lại một lần sau khôi phục. Đóng bình thường, hủy và kết thúc ngoại lệ chờ luồng đồng bộ đã nhận thật sự thoát, rồi mới giải phóng quyền sở hữu lập lịch.

Làm mới thủ công giữ hành vi thực thi ngay trang nguồn đã chọn; chế độ RSS tiếp tục dùng chu kỳ RSS cấu hình, tìm kiếm chủ động vẫn dùng chu kỳ tìm kiếm đăng ký theo dõi độc lập. Giá trị mặc định nội bộ của lịch tự động không thêm mục cấu hình người dùng.

## Chẩn đoán và kiểm chứng

Tiến độ lập lịch cung cấp `finished`, `running_sites` và `next_refresh_at`; kết quả thực tế của trang nguồn đi vào hoạt động làm mới đăng ký theo dõi. `subscription.refresh.site` đếm theo kết quả, `subscription.refresh.site.duration` ghi thời gian một trang nguồn; chỉ số không dùng tên trang nguồn, tên miền hoặc ID đăng ký theo dõi làm nhãn.

Lối vào hồi quy xem [hướng dẫn kiểm thử](../testing.md) (tiếng Trung, mục lịch làm mới đăng ký theo dõi tự động). Kiểm chứng dùng thời gian ảo, trang nguồn tổng hợp, bộ đệm tạm và rào luồng thật, bao phủ ban đêm, múi giờ, làm nguội, trang nguồn chậm, hợp nhất bộ đệm, khôi phục khớp và quyền sở hữu dừng, không truy cập tài khoản thật.
