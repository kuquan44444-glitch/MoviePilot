# Khóa truy cập gốc của ứng dụng

> Bản dịch tiếng Việt của [../native-passkeys.md](../native-passkeys.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn.

Giao thức gốc dùng RP cố định `movie-pilot.org`. iOS, Android và HarmonyOS lấy thách thức dùng một lần trực tiếp từ thể hiện tự triển khai hiện tại, rồi gọi bộ xác thực hệ thống và trả phản hồi cho thể hiện đó. Tài khoản, khóa công khai thông tin xác thực và mã thông báo đăng nhập vẫn do từng thể hiện quản lý, không thêm kho tài khoản trung tâm. Bật chính thức phụ thuộc chữ ký cuối cùng của ứng dụng, liên kết tên miền và khả năng hệ thống; giao diện tồn tại không có nghĩa các điều kiện bên ngoài này đã hoàn tất.

## Cấu hình thể hiện

Cài đặt mới không cần điền thủ công biến môi trường tên miền: quản trị viên đăng nhập ứng dụng bằng mật khẩu/OTP trước, mở "Cài đặt → Khóa truy cập → Bật địa chỉ hiện tại", kiểm tra lối vào đầy đủ trong hộp thoại rồi xác nhận, sau đó thêm khóa ứng dụng đầu tiên. Bản ghi xác nhận lưu trong cấu hình hệ thống của thể hiện hiện tại, ba nền tảng dùng chung. Người dùng thông thường không thể tuyên bố lối vào; yêu cầu ẩn danh, tiêu đề Host và thăm dò đăng nhập đều không tự thêm địa chỉ tin cậy. Sau khi có thông tin xác thực gốc mới hiển thị nút khóa truy cập ở trang đăng nhập.

- `APP_DOMAIN`: lối vào thể hiện đầy đủ, ví dụ `https://nas.example/moviepilot` (không viết giao thức thì chuẩn hóa theo `https://`). Tự động thêm vào danh sách cho phép xác thực gốc.
- `PASSKEY_NATIVE_INSTANCE_URLS`: lối vào bổ sung phân tách bằng dấu phẩy, ví dụ địa chỉ mạng nội bộ, tên miền dự phòng hoặc đường dẫn con proxy ngược. Chỉ quản trị viên tuyên bố được; không dùng ký tự đại diện. Cũng có thể qua "Bật địa chỉ hiện tại" của ứng dụng thêm lối vào cho phép, tối đa 32; lối vào chưa tuyên bố không đăng ký hoặc đăng nhập được.
- `PASSKEY_NATIVE_IOS_ORIGIN`: mặc định `https://movie-pilot.org`, vẫn phải hoàn tất liên kết Associated Domains trong gói cài đặt cuối cùng và tên miền chính thức.
- `PASSKEY_NATIVE_ANDROID_ORIGIN`: mặc định tích hợp nguồn chứng thư ký APK chính thức `android:apk-key-hash:EMhXiAVptikj1He-2TWXkQOJ0ODMwVzfYSDteTSTSgw` (tương ứng Base64URL không đệm của SHA-256 chứng thư trong `https://movie-pilot.org/.well-known/assetlinks.json`). Không điền chứng thư gỡ lỗi hoặc chỉ dựa tên gói tin cậy gói cài đặt. Trong thời gian luân chuyển có thể phân tách nguồn chứng thư tin cậy bằng dấu phẩy.
- `PASSKEY_NATIVE_HARMONY_ORIGIN`: mặc định `https://movie-pilot.org` (tương ứng `https://movie-pilot.org/.well-known/applinking.json`). Vẫn cần hoàn tất xác minh tên miền App Linking trong bảng điều khiển Huawei và kiểm chứng nguồn `clientDataJSON` thực tế trên máy thật gói ký chính thức HarmonyOS 6.0+; nếu nền tảng trả nguồn gốc khác, phải cập nhật hợp đồng kiểm chứng và kiểm thử tương ứng trước, không tạm bỏ qua xác minh nguồn.

Khuyến nghị dùng thể hiện HTTPS có TLS hợp lệ. Liên kết HTTP mạng nội bộ không cung cấp tính bảo mật, RP cố định không bảo vệ được mã thông báo phiên bị đánh cắp; TLS tự ký cũng cần người dùng xác nhận tin cậy độc lập. Lối vào cấu hình chuẩn hóa giao thức, máy chủ, cổng mặc định và dấu gạch chéo cuối, giữ cổng không mặc định và đường dẫn proxy ngược. Quyền sở hữu tài khoản giữa các bí danh vẫn do cùng cơ sở dữ liệu thể hiện quyết định.

## Giao thức REST

Tiền tố đường dẫn là `/api/v1/mfa/passkey`, giá trị nền tảng `ios`, `android`, `harmony`.

| Giao diện | Xác thực | Yêu cầu và phản hồi |
|---|---|---|
| `GET /native/status?platform=...&instance_url=...` | Ẩn danh | Bao chuẩn `data={available,enabled,reason}`; `instance_url` tùy chọn, khi truyền sẽ kiểm chứng địa chỉ đã tuyên bố chưa; `available` nghĩa cấu hình đủ điều kiện cấp, `enabled` còn yêu cầu thể hiện này đã có thông tin xác thực gốc, `reason` khi không dùng được trả `platform_not_configured`, `instance_url_not_configured` hoặc `instance_url_mismatch` |
| `POST /native/instance` | Quản trị viên đang hoạt động | `{platform,instance_url}`; sau xác nhận rõ ràng thêm lối vào cho phép lũy đẳng, nguyên tử, trả dữ liệu giống status; người dùng thông thường 403, lối vào không hợp lệ/nền tảng bị tắt 400 |
| `POST /native/register/start` | Người dùng đang hoạt động hiện tại | `{platform,instance_url,name?}`; bao chuẩn `data={options,transaction_token}` |
| `POST /native/register/finish` | Cùng người dùng | `{credential,transaction_token}`; bao thành công/thất bại chuẩn |
| `POST /native/authenticate/start` | Ẩn danh | `{platform,instance_url,username?}`; bao chuẩn `data={options,transaction_token}` |
| `POST /native/authenticate/finish` | Ẩn danh | `{credential,transaction_token}`; thành công trả hợp đồng Token gốc hiện có, thất bại là HTTP 401 |
| `GET /list` | Người dùng đang hoạt động hiện tại | Hợp đồng danh sách hiện có thêm `client=web|native` và `platform` có thể trống, không trả khóa công khai thông tin xác thực hoặc user handle |
| `POST /delete` | Người dùng đang hoạt động hiện tại | Dùng tiếp `{passkey_id,password}`; máy chủ kiểm chứng mật khẩu và quyền sở hữu người dùng |

`instance_url` chỉ dùng chọn lối vào hiện tại trong danh sách cho phép quản trị viên tuyên bố, không quyết định RP, Origin hoặc người dùng đích. Đăng ký không phụ thuộc enabled: người dùng đã đăng nhập thêm được khóa gốc đầu tiên. Ứng dụng chỉ gọi khả năng hệ thống sau khi người dùng nhấp, không tự thử lại xác thực dùng một lần vì lỗi mạng, hủy hoặc hết thời gian.

## Thách thức và ranh giới an toàn

Thách thức gốc sau giải mã cố định 69 byte: `MPN1\0` (5 byte) + `SHA-256(lối vào thể hiện đầy đủ đã chuẩn hóa)` (32 byte) + số ngẫu nhiên an toàn (32 byte). Ba nền tảng phải kiểm chứng dấu và bản tóm tắt thể hiện hiện tại trước khi gọi bộ xác thực hệ thống, ngăn thể hiện độc hại chuyển tiếp thách thức của thể hiện khác; chỉ kiểm chứng RP cố định không đủ cách ly này.

Máy chủ lưu mã thông báo giao dịch dùng một lần, thách thức, mục đích đăng ký/đăng nhập, loại native, RP cố định, nền tảng, danh sách nguồn chính xác khi cấp, người dùng liên kết trước và danh sách thông tin xác thực thể hiện hiện tại cho phép. Giao diện hoàn tất tiêu thụ giao dịch nguyên tử trước, rồi kiểm chứng mọi ranh giới; nguồn lấy giao với cấu hình hiện tại để hỗ trợ thu hồi. Lối vào thể hiện chuẩn hóa theo UTS46 không chuyển tiếp, IPv6 nén, đường dẫn UTF-8 và thoát phần trăm chữ hoa, giữ dấu gạch chéo đã mã hóa; vectơ vàng cùng nguồn của máy chủ và ứng dụng cùng ràng buộc bản tóm tắt MPN1. Mọi lần thử hoàn tất đều làm giao dịch mất hiệu lực. Quy trình gốc luôn yêu cầu xác minh người dùng, không hạ cấp theo `PASSKEY_REQUIRE_UV` của web.

User handle đăng ký là định danh ngẫu nhiên 32 byte của người dùng hiện tại trên thể hiện hiện tại, tái dùng từ bản ghi gốc đã có của người dùng này trên thể hiện; không suy ra xác định từ tên người dùng, ID cơ sở dữ liệu hoặc APP_DOMAIN. Thể hiện khác nhau dù cùng tên người dùng hoặc cấu hình localhost vẫn cách ly lẫn nhau. ID thông tin xác thực hệ thống phải thuộc danh sách cho phép khi cấp và người dùng cơ sở dữ liệu hiện tại, ứng dụng không tự báo phạm vi người dùng.

## Di chuyển và quay lui

Di chuyển cơ sở dữ liệu `bd47f1c9e2a6` thêm `rp_id`, `platform`, `user_handle` có thể trống cho passkey, không viết lại thông tin xác thực cũ. RP của bản ghi cũ giữ dấu trống, chỉ đi giao thức web gốc; bản ghi gốc chỉ xác minh qua giao thức native. Nền tảng đăng ký gốc là metadata quản trị, không ngăn cùng thông tin xác thực đồng bộ hệ thống đăng nhập liên nền tảng hỗ trợ.

Khóa web cũ bị RP gốc của thể hiện liên kết, không thể sửa metadata rồi mạo danh khóa gốc RP cố định. Người dùng đăng nhập ứng dụng đã nâng cấp bằng mật khẩu/OTP hiện có trước, thêm khóa ứng dụng mới trong "Cài đặt → Khóa truy cập"; khóa web cũ vẫn dùng được và xóa độc lập. Máy chủ cũ hoặc nền tảng chưa cấu hình ẩn lối vào đăng nhập gốc, giữ lối vào mật khẩu và Cloudflare Access, không tự mở trình duyệt bù.

Quay lui ứng dụng không xóa thông tin xác thực cơ sở dữ liệu. Nếu muốn quay lui cấu trúc cơ sở dữ liệu, phải xóa khóa gốc qua cài đặt tài khoản hiện tại trước; di chuyển sẽ từ chối hạ cấp khi vẫn có bản ghi gốc, tránh phân loại nhầm thành thông tin xác thực web. Xóa bản ghi máy chủ không tự loại bỏ khóa riêng của trình quản lý mật khẩu hệ thống, khi cần người dùng tự loại bỏ.

## Nghiệm thu phát hành

iOS cần Team ID + Bundle ID cuối cùng, entitlement ký hợp lệ có `webcredentials:movie-pilot.org`, cùng App ID tương ứng của AASA cùng tên miền. IPA chưa ký hoặc ký lại cá nhân tùy ý không thể giả định kế thừa liên kết chính thức. Android cần `assetlinks.json` tương ứng chứng thư gói cài đặt cuối cùng, nguồn máy chủ phải khớp cùng chứng thư. HarmonyOS từ 6.0.0 / API 20 cung cấp FIDO2, vẫn cần kiểm tra App Linking của RP chính xác, appIdentifier chính thức, khả năng hệ thống và nguồn clientDataJSON thực tế; thiết bị không hỗ trợ giữ cách đăng nhập gốc.

Trước khi lên tuyến, kiểm chứng trên máy thật từng hệ thống hỗ trợ: đăng ký lần đầu, đăng nhập bình thường không trình duyệt, hủy/hết thời gian, chuyển thể hiện/tài khoản, tài khoản khác cùng tên, thể hiện khác cùng ID cục bộ, đường dẫn con proxy ngược, khóa web cũ cùng tồn tại, xóa và từ chối phát lại. Kiểm thử xây dựng, trình giả lập và mật mã tổng hợp ghi riêng, không thay thế chữ ký chính thức và nghiệm thu máy thật.
