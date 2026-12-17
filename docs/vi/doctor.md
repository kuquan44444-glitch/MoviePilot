# Chẩn đoán và tự cứu với MoviePilot Doctor

> Bản dịch tiếng Việt của [../doctor.md](../doctor.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn.

`moviepilot doctor` là lối vào chẩn đoán ngoại tuyến, phù hợp khi WebUI, API máy chủ, Agent hoặc plugin đều không dùng được. Nó không gọi API máy chủ MoviePilot mà kiểm tra trực tiếp cấu hình cục bộ, tệp vận hành, tiến trình, cổng, nhật ký, thư viện phụ thuộc, cơ sở dữ liệu, tài nguyên giao diện và môi trường Docker.

## Dùng nhanh

Cài đặt từ mã nguồn cục bộ:

```shell
moviepilot doctor
moviepilot doctor --json
moviepilot doctor --fix
```

Khởi động ở chế độ an toàn:

```shell
moviepilot start --safe
```

Hộp chứa Docker vẫn đang chạy hoặc ở trạng thái giữ chẩn đoán:

```shell
docker exec -it <container> moviepilot doctor
docker exec -it <container> moviepilot doctor --json
```

Khi hộp chứa đã thoát, có thể dùng cùng ảnh, gắn thư mục cấu hình để chạy:

```shell
docker run --rm --entrypoint python -v <config-dir>:/config <image> -m app.cli doctor
```

## Nội dung chẩn đoán

Mặc định Doctor thực hiện kiểm tra chỉ đọc:

- Đường dẫn chạy: thư mục chương trình, thư mục cấu hình, thư mục nhật ký, trình thông dịch Python
- Cấu hình quan trọng: `API_TOKEN`, `PORT`, `NGINX_PORT`, định dạng proxy, chế độ an toàn
- Cấu trúc tiến trình: chế độ đầy đủ tính năng bắt buộc dùng `API_WORKERS=1`, tránh plugin, bộ lập lịch, bộ giám sát và quy trình khởi động lặp
- Tiến trình và cổng: trạng thái lắng nghe cổng máy chủ và giao diện, tệp runtime có hết hạn hay không
- Manh mối nhật ký: lỗi trong 24 giờ gần nhất của nhật ký máy chủ, nhật ký khởi động, nhật ký giao diện và nhật ký plugin
- Thư viện phụ thuộc cốt lõi: FastAPI, Pydantic, SQLAlchemy, Uvicorn, CloakBrowser... có nhập được hay không
- Cơ sở dữ liệu: SQLite mở chỉ đọc và kiểm tra toàn vẹn; PostgreSQL mặc định kiểm tra cấu hình
- Tài nguyên giao diện: `version.txt`, `service.js` hoặc tệp tĩnh cốt lõi có tồn tại hay không
- Docker: `/config`, môi trường ảo và lệnh `moviepilot` trong hộp chứa có dùng được hay không

`--deep` bật các kiểm tra có thể chậm hơn hoặc phụ thuộc môi trường hơn, ví dụ khả năng kết nối TCP tới PostgreSQL.

Trạng thái tổng thể chỉ tổng hợp các mục chẩn đoán ảnh hưởng vận hành cốt lõi của MoviePilot. Nhật ký độc lập của plugin và bất thường hệ con plugin nhận diện rõ trong nhật ký chính vẫn được giữ làm mục chẩn đoán `warn/degraded`, nhưng `affects_report_status` của chúng là `false`, không tự hạ trạng thái tổng thể từ `healthy` xuống `degraded`; nếu cùng nhật ký còn lỗi cốt lõi, lỗi cốt lõi vẫn tham gia tổng hợp trạng thái.

Doctor tổng hợp phát hiện nhật ký theo hai thành phần cốt lõi và plugin, đồng thời khử trùng lặp lỗi giống nhau trong nhật ký chính, bản sao console và nhật ký độc lập của plugin. Trong bản tóm tắt JSON, `warn` giữ tổng số cảnh báo, `advisory` thống kê riêng các mục khuyến nghị không ảnh hưởng trạng thái tổng thể; `context.log_files`, `matches` và `unique_matches` của phát hiện nhật ký lần lượt cho biết nguồn, số lần khớp gốc và số lần khớp sau khử trùng lặp.

## Khả năng tự cứu

`moviepilot doctor --fix` chỉ sửa chữa an toàn trong danh sách cho phép:

- Dọn tệp runtime trỏ tới tiến trình đã thoát
- Khi không bị biến môi trường hệ thống khóa, tạo giá trị hợp lệ cho `API_TOKEN` bị thiếu hoặc quá ngắn

Doctor không tự xóa cơ sở dữ liệu, sửa Docker Compose, quay lui di chuyển, tắt nhiều plugin hoặc xóa dữ liệu người dùng.

## Chế độ an toàn

`moviepilot start --safe` hoặc `MOVIEPILOT_SAFE_MODE=true` sẽ bỏ qua trong lần khởi động này:

- Nạp plugin bên thứ ba và đồng bộ plugin
- Bộ lập lịch và tác vụ định kỳ của Agent
- Giám sát thư mục
- Đăng ký lệnh
- Dịch vụ nền của quy trình

Chế độ an toàn không sửa cấu hình người dùng, phù hợp để khôi phục lối vào quản trị trước khi plugin, tác vụ lập lịch hoặc Agent khiến máy chủ không khởi động được. Sau khi sửa xong, bỏ biến môi trường hoặc khởi động lại bằng `moviepilot start` thông thường để khôi phục đầy đủ tính năng.

Chế độ đầy đủ tính năng của MoviePilot V3 chỉ hỗ trợ `API_WORKERS=1`. Khi cấu hình giá trị lớn hơn, lối vào chính và lifespan ASGI bên ngoài đều từ chối chạy trước khi di chuyển cơ sở dữ liệu và khởi động tác vụ nền, đồng thời Doctor đưa ra mục thất bại. Chế độ an toàn vì bỏ qua mặt điều khiển nên cho phép tạm dùng nhiều worker, nhưng Doctor sẽ đánh dấu là suy giảm; sau khi xử lý sự cố nên khôi phục một worker.

## Chẩn đoán Docker

Ảnh Docker do supervisor trong hộp chứa quản lý Nginx và tiến trình máy chủ; máy chủ thoát bất thường thì supervisor tự kéo dậy. Khi cần chẩn đoán có thể chạy:

```shell
docker exec -it <container> moviepilot doctor
```

Dockerfile đồng thời cung cấp `HEALTHCHECK` để đánh dấu trạng thái sức khỏe hộp chứa. Khởi động lại tiến trình ứng dụng do supervisor trong hộp chứa phụ trách, chính sách khởi động lại của Docker chỉ ảnh hưởng khôi phục toàn bộ hộp chứa.

Kiểm tra sức khỏe của ảnh truy cập `/health/ready` công khai. curl chờ tối đa 2 giây để thiết lập kết nối, toàn bộ yêu cầu tối đa 3 giây, thoát trước thời gian chờ 5 giây của Docker. Hộp chứa cũ cần kéo ảnh chứa bản sửa và tạo lại mới cập nhật được kiểm tra sức khỏe; chỉ cập nhật mã ứng dụng trong hộp chứa hoặc khởi động lại hộp chứa không thay đổi lệnh thăm dò.

`/health/ready` chỉ trả 200 sau khi di chuyển cơ sở dữ liệu, kiểm chứng Alembic head và khởi động vòng đời hoàn tất. Khởi động thất bại hoặc đang tắt trả 503. Nếu cần xác nhận riêng tiến trình và vòng lặp sự kiện có phản hồi hay không, truy cập `/health/live`. Hai đầu thăm dò này không cần mã thông báo, phản hồi chỉ gồm trạng thái tối thiểu, không cung cấp đường dẫn cơ sở dữ liệu, revision, tên plugin hoặc ngăn xếp ngoại lệ; nguyên nhân chi tiết nên xem qua `moviepilot doctor` cục bộ, chẩn đoán Agent có kiểm soát hoặc kênh quản trị viên.

Nếu cần giới hạn ảnh hưởng của tiến trình tăng bất thường lên máy chủ, có thể đặt `pids_limit` dưới dịch vụ MoviePilot trong Compose. Trước hết dùng `docker stats` quan sát đỉnh PIDS khi trình duyệt, plugin và tác vụ đồng thời chạy, đồng thời chừa dư địa cho máy chủ khởi động lại. Khi chạm giới hạn, supervisor cũng có thể không tạo được tiến trình mới.

## Telegram gián đoạn nhận tin

Dò dài (long polling) Telegram thất bại sẽ tự thử lại theo giãn cách lũy thừa, giới hạn chờ mặc định 60 giây. Lần thất bại đầu tiên ghi ngay cảnh báo `Telegram消息拉取失败`; khi thất bại kéo dài, sau khi yêu cầu thất bại trả về, ít nhất mỗi 60 giây ghi một lần, gồm số lần thất bại liên tục, thời lượng từ lần thất bại đầu, số giây chờ tiếp theo và lỗi mới nhất. Sau khi khôi phục ghi `Telegram消息拉取已恢复`, đồng thời cho biết số lần thất bại liên tục và thời lượng lần này.

Khi xử lý, giữ cảnh báo thất bại kéo dài mới nhất, phân biệt hết thời gian kết nối hoặc đọc với lỗi API Telegram trả về. Qua cùng proxy truy cập trang chủ Telegram thành công không chứng minh dò dài `getUpdates` dùng được; Doctor hoặc kiểm tra sức khỏe hộp chứa bình thường cũng không chứng minh Telegram nhận tin bình thường. Ngăn xếp luồng dừng ở `Event.wait()` của giãn cách sẽ biểu hiện chờ futex, chỉ dựa trạng thái chờ của `/proc` không thể kết luận khóa chết nội bộ. Khi chưa khôi phục, giữ nhật ký thất bại và ngăn xếp gọi luồng trước, rồi nạp lại cấu hình thông báo; không thu thập hoặc công khai biến cục bộ như mã thông báo Bot.

## Tích hợp phản hồi Issue

Kịch bản thu thập chẩn đoán của skill `feedback-issue` tự động gọi `moviepilot doctor --json` và ghi tóm tắt doctor vào bản xem trước cùng nội dung Issue cuối cùng. JSON doctor đầy đủ nằm trong tệp diagnostics vận hành, mặc định không dán trực tiếp vào Issue để tránh lộ đường dẫn máy cục bộ và đầu ra quá dài. Mẫu nhật ký cùng loại lặp liên tục giữ dòng đầu, dòng cuối và số lần lặp, tránh nhật ký dò hoặc chờ đẩy mất ngữ cảnh lỗi thật.
