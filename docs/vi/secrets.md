# Dùng Docker / Kubernetes Secrets

> Bản dịch tiếng Việt của [../secrets.md](../secrets.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn.

MoviePilot V3 hỗ trợ gắn cấu hình triển khai dưới dạng tệp UTF-8 vào `/run/secrets/`, ví dụ `/run/secrets/API_TOKEN`, `/run/secrets/GITHUB_TOKEN` hoặc `/run/secrets/DB_POSTGRESQL_PASSWORD`. Nội dung tệp đi thẳng vào phân tích cấu hình, không xuất thành biến môi trường tiến trình, không sao chép vào `app.env`. Khả năng này dành cho cấu hình triển khai của chương trình chính, không đọc cấu hình cơ sở dữ liệu của plugin.

Thứ tự ưu tiên cấu hình là: **tham số khởi tạo rõ ràng > biến môi trường tiến trình > `<CONFIG_DIR>/app.env` > tệp secret > giá trị mặc định của trường**. Cài đặt Web thường ghi vào `app.env`; mục do biến môi trường quản lý vẫn từ chối ghi ngược từ giao diện. Chỉ cần trong thư mục tồn tại mục secret cùng tên (kể cả tệp không hợp lệ, thư mục hoặc mục bị nguồn ưu tiên cao hơn che), giao diện và tự động sửa đều không ghi `app.env` cho nó, đồng thời nhắc sửa tệp rồi khởi động lại. Gửi với giá trị gốc không đổi thì không cần cập nhật.

## Thư mục và định dạng

- Mặc định đọc `/run/secrets`; thư mục không tồn tại thì lặng lẽ dùng nguồn khác và giá trị mặc định.
- Đặt `MOVIEPILOT_SECRETS_DIR` trong **biến môi trường tiến trình** để đổi thư mục, tương thích `SECRETS_DIR`; biến đầu ưu tiên. Đặt rõ ràng thành chuỗi rỗng, `false`, `off` hoặc `0` để tắt secrets. Công tắc thư mục được xác định khi nhập module, không đọc từ `app.env` hoặc tệp secret. `CONFIG_DIR` vẫn nên đặt trong môi trường tiến trình.
- Tên tệp phải khớp hoàn toàn chữ hoa/thường với mục cấu hình, ví dụ `API_TOKEN`, không viết thành `api_token`.
- Tệp ghi **giá trị trần**, đừng sao chép dấu ngoặc ngoài của `app.env`; dấu ngoặc thuộc nội dung tệp.
- Nội dung dùng UTF-8, cho phép BOM UTF-8; khoảng trắng đầu/cuối và ký tự xuống dòng cuối bị loại bỏ, xuống dòng bên trong được giữ.
- Trường list / dict dùng JSON, ví dụ nội dung `ALLOWED_HOSTS` là `["https://mp.example.com"]`, `DB_CONNECT_ARGS` là `{"connect_timeout": 10}`.
- Tệp rỗng, UTF-8 không hợp lệ, JSON không hợp lệ, lỗi loại hoặc ràng buộc trường, `API_TOKEN` quá ngắn sẽ bị bỏ qua theo từng mục, nhật ký chỉ nhắc tên trường. `API_TOKEN` cần ít nhất 16 ký tự; khi không có nguồn hợp lệ khác thì giữ trạng thái chưa cấu hình, không tạo khóa khác cho mã thông báo bên ngoài không hợp lệ. Thư mục sai hoặc quyền đọc sai cũng cảnh báo, hãy sửa gắn kết và quyền người dùng chạy.
- Hỗ trợ liên kết tượng trưng của tệp chiếu K8s. Sau khi luân chuyển nội dung tệp bắt buộc khởi động lại MoviePilot; tiến trình hiện tại không nạp nóng.
- Hiện không hỗ trợ quy ước `XXX_FILE`. Đường dẫn tùy ý cho một mục có thể thực hiện bằng cách gắn tệp cùng tên vào thư mục secrets.

## Ví dụ Compose

```yaml
services:
  moviepilot:
    image: jxxghp/moviepilot-v3:latest
    volumes:
      - ./config:/config
    secrets:
      - source: moviepilot_api_token
        target: API_TOKEN
      - source: moviepilot_github_token
        target: GITHUB_TOKEN

secrets:
  moviepilot_api_token:
    file: ./private/api_token
  moviepilot_github_token:
    file: ./private/github_token
```

Đặt khóa thật vào tệp tương ứng trong `./private/` và loại khỏi quản lý phiên bản; tệp Compose chỉ tham chiếu đường dẫn. Docker Swarm có thể đổi khai báo cấp trên thành secret bên ngoài đã có; Kubernetes có thể chiếu key của Secret theo tên cấu hình vào `/run/secrets`. Cung cấp quyền chỉ đọc phù hợp theo nền tảng triển khai, bảo đảm người dùng chạy MoviePilot đọc được.

## Di chuyển từ cấu hình cũ

Chuẩn bị tệp secret trước, rồi loại bỏ giá trị cùng tên khỏi biến môi trường điều phối và `app.env`, cuối cùng khởi động lại. Khi giá trị ưu tiên cao vẫn tồn tại, nó tiếp tục có hiệu lực và luân chuyển secret không ghi đè được. Giá trị lịch sử đã ghi trong `app.env` cần xóa thủ công cả dòng; "xóa trống" trên giao diện có thể ghi giá trị mặc định của trường, không đồng nghĩa xóa mục ghi đè. Cấu hình do bên ngoài quản lý không thể qua Web hoặc CLI đổi thành cấu hình cục bộ; cần loại bỏ gắn kết secret và khởi động lại trước.
