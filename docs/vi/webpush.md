# Quyền sở hữu tài khoản thông báo trình duyệt

> Bản dịch tiếng Việt của [../webpush.md](../webpush.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn.

Đăng ký trình duyệt liên kết tài khoản cục bộ đang bật hiện tại mà máy chủ đọc, dùng danh tính thông báo bất biến của tài khoản đó. Đổi tên không thay đổi quyền sở hữu; tài khoản bị tắt thì ngừng gửi, xóa tài khoản thì xóa dây chuyền thiết bị. Tài khoản tạo lại cùng tên hoặc cùng khóa chính không kế thừa thiết bị cũ. Tài khoản kênh nội bộ không thể đăng ký thông báo trình duyệt.

Sau khi đăng nhập, trình duyệt gửi `endpoint` và `keys` của `PushSubscription` hiện tại tới `POST /api/v1/message/webpush/subscribe`:

```json
{
  "endpoint": "https://push.example/subscription",
  "keys": {"p256dh": "browser-public-key", "auth": "browser-auth-secret"}
}
```

Yêu cầu nhận hai trường này và `expirationTime` tùy chọn của `toJSON()` gốc trình duyệt, trường sau không tham gia quyền sở hữu hoặc lưu trữ. Tham số quyền sở hữu phía ứng dụng như `owner`, `user_id` trả `422`; máy chủ không tin tên người dùng hoặc danh tính tài khoản ứng dụng lưu. Điểm cuối yêu cầu HTTPS, hai khóa phải cung cấp đầy đủ. Phản hồi dùng bao `Response` hiện có, thành công là `{"success":true}`, không trả owner hoặc khóa.

Cùng điểm cuối cùng tài khoản đăng ký cập nhật lũy đẳng theo điểm cuối, mỗi lần tạo phiên bản mới. Cùng điểm cuối đổi liên kết sang tài khoản khác cần đăng nhập hợp lệ hiện tại và bằng chứng nắm giữ hai khóa đăng ký hiện có khớp hoàn toàn; không khớp trả `409`, không ghi đè đăng ký tài khoản gốc. Trình duyệt nên đọc lại `pushManager.getSubscription()`, khi cần hủy đăng ký trình duyệt cũ và tạo lại, không đoán hoặc sửa khóa. Khóa đăng ký có khả năng đổi liên kết thiết bị, không ghi vào nhật ký, không chia sẻ với trình duyệt khác.

Chủ động đăng xuất trước đồng bộ thu hồi thế hệ thông báo trình duyệt dùng chung, rồi trong yêu cầu giữ danh tính Bearer cũ gọi `POST /api/v1/message/webpush/unsubscribe`, đồng thời hủy đăng ký máy này. Đăng xuất xóa ngay trạng thái đăng nhập web, không phụ thuộc máy chủ trực tuyến; khi hủy máy này hoặc thu hồi phía máy chủ chưa xác nhận đầy đủ sẽ hiển thị nhắc, không thể tuyên bố máy chủ đã hủy liên kết. Máy chủ cũ thiếu giao diện hủy đăng ký cũng hủy đăng ký máy này. Chỉ thiết bị của tài khoản hiện tại và khóa khớp mới bị máy chủ hủy; hủy liên tài khoản và hủy lặp trả cùng phản hồi thành công và không tạo tác dụng phụ.

Giao diện cho phép mọi tài khoản cục bộ đã đăng nhập đăng ký. Thẻ trình duyệt cùng nguồn dùng chung một dấu tài khoản thông báo (ID tài khoản, thế hệ ngẫu nhiên và trạng thái luân chuyển, không lưu mã thông báo, khóa, cũng không tham gia ủy quyền máy chủ). Làm mới nền và khôi phục phiên cũ không thể giành lại thông báo của tài khoản khác; đăng nhập rõ ràng hoặc nhấp bật mới chọn được tài khoản thông báo mới. Đổi tài khoản hủy điểm cuối cũ trước rồi tạo đăng ký mới, từng bước bất đồng bộ kiểm lại tài khoản và thế hệ; yêu cầu cũ dù đã gửi cũng chỉ đăng ký được điểm cuối cũ đã hủy. Khi hỗ trợ Web Locks, tuần tự thêm thao tác các thẻ; không hỗ trợ vẫn dựa thế hệ dùng chung và hủy điểm cuối cũ. Bộ lưu trữ dùng chung không dùng được thì không tự đăng ký, cần khôi phục bộ lưu trữ trang trình duyệt rồi thử lại. Làm mới mã thông báo và khôi phục cùng tài khoản giữ điểm cuối, khởi động lại hoặc xác thực mất hiệu lực không bị coi là người dùng chủ động hủy đăng ký.

Thông báo cá nhân, quản trị viên và mọi người dùng rõ ràng đều dùng đích tài khoản bất biến chuỗi thông báo đã chọn; thiếu đích không phát sóng ngầm. `POST /api/v1/message/webpush/send` chuyên dụng của siêu quản trị viên chọn độc lập mọi thiết bị đã sở hữu của tài khoản hợp lệ hiện tại. Người dùng thông thường không gọi được. Cả hai đường đều không dùng bảng đăng ký không chủ sở hữu kiểu cũ.

Đăng ký mới ghi vào bảng `webpushsubscription`, giữ sau khởi động lại tiến trình. Dọn dẹp 404/410 so sánh đồng thời điểm cuối, owner và phiên bản đăng ký; thất bại đến muộn của yêu cầu mạng cũ không xóa thiết bị mới sau đăng ký lại hoặc đổi tài khoản. Thất bại khác giữ đăng ký chờ xử lý sau.

Giai đoạn đăng ký chỉ kiểm chứng định dạng thông điệp HTTPS, không thực hiện DNS hoặc kết nối từ xa. Trước mỗi lần gửi thực tế, bộ gửi giao thức tái dùng chính sách an toàn URL của máy chủ để từ chối kết quả DNS không công cộng, hỗn hợp và không phân giải được, đồng thời cấm chuyển hướng HTTP. Địa chỉ đầy đủ trong nội dung phản hồi và ngoại lệ mạng tầng dưới không đi vào nhật ký lỗi đẩy. Kiểm chứng an toàn DNS và thiết lập kết nối HTTP không liên kết cùng kết quả phân giải, vẫn tồn tại cửa sổ thay đổi DNS giữa kiểm tra và sử dụng; thay đổi này không tuyên bố đã loại bỏ rủi ro DNS rebinding.

Di chuyển kênh tin nhắn thống nhất `62c91ad8b057` thiết lập bảng quyền sở hữu thiết bị. `global_vars.SUBSCRIPTIONS`, khóa và phương pháp đăng ký đã tồn tại đối ngoại giữ ABI tiến trình, nhưng đăng ký không chủ sở hữu không nhập vào bảng mới hoặc tham gia gửi; trình duyệt phải đăng ký lại sau đăng nhập hợp lệ. Di chuyển danh tính và quyền không hỗ trợ hạ cấp tự động, quay lui cần khôi phục bản sao lưu cơ sở dữ liệu đầy đủ trước nâng cấp.
