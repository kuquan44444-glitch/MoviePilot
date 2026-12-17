# Kênh tin nhắn, quy tắc và ủy quyền

Bản dịch tiếng Việt của [../channel-authorization.md](../channel-authorization.md); khi có khác biệt, bản gốc là chuẩn. Lệnh, đường dẫn, tên cấu hình và khối mã được giữ nguyên.

## Lối vào cài đặt

Quản lý nhóm thẻ "Kênh tin nhắn" tại "Cấu hình → Tin nhắn & Tương tác". Nhấn thẻ mặc định mở cấu hình kết nối; menu thêm và nút chuyển trong hộp thoại cung cấp cấu hình kết nối, quản lý thông báo, quản lý tương tác. Trang và điều kiện quy tắc khả dụng do năng lực thật của kênh quyết định; kênh không hỗ trợ bot nhận tin chỉ cung cấp quản lý thông báo.

Cấu hình kết nối phụ trách tài khoản nền tảng, thông tin xác thực, cách kết nối và công tắc tổng kết nối; quản lý thông báo phụ trách thông báo chủ động, khán giả và quy tắc gửi; quản lý tương tác phụ trách lần đầu sử dụng, tải tự động và lệnh. Ba tài nguyên được lưu rõ ràng riêng biệt, chuyển đổi giữ bản nháp, không tự ghi đè cài đặt khác. Thẻ dùng thao tác tạo mới, lưu, xóa và kéo thả nhất quán với các trang cài đặt khác.

Thành viên thường khi bật trợ lý thông minh có thể qua Agent được kiểm soát để tìm kiếm, đăng ký theo dõi và tải xuống (tác vụ hẹn giờ bật riêng); khi chưa bật trợ lý, chưa bật tiếp quản toàn cục hoặc dùng rõ `/noai`, thành viên thường đã được phê duyệt vẫn có thể dùng tương tác văn bản media và nút truyền thống trong phạm vi năng lực tìm kiếm, đăng ký theo dõi, tải xuống đã được ủy quyền. Lệnh quản trị truyền thống, phiên quản trị cũ và nút quản trị vẫn chỉ quản trị viên kênh dùng được. Vai trò quản trị viên cho phép thao tác quản lý phiên bản, khi cài đặt cần kiểm tra riêng. Danh tính thành viên cách ly theo phiên bản thông báo và ID người dùng nền tảng, cùng một người trong các bot khác nhau được ủy quyền riêng. Biệt danh, ID nhóm và ID bot không thay thế danh tính người dùng.

Ủy quyền kênh và cài đặt thông báo toàn cục nằm bên phải nhóm thẻ. Cài đặt thông báo toàn cục quản lý mẫu, phạm vi thông báo và thời gian gửi toàn cục; ủy quyền kênh xử lý đơn, năng lực thành viên, trạng thái liên kết tài khoản và vô hiệu hóa.

Trước khi xóa kết nối sẽ hiển thị thông báo, tương tác, thành viên và tác vụ hẹn giờ bị ảnh hưởng, đồng thời kiểm tra phiên bản ba tài nguyên. Sau xác nhận sẽ xóa trực tiếp kết nối, hai mục đích sử dụng và cấu hình thứ tự. Tên được giải phóng ngay, tạo lại cùng tên dùng danh tính mới; ủy quyền, tác vụ và tin nhắn đang gửi cũ vẫn gắn danh tính gốc, không thể kế thừa hoặc bật lại. Tạm dừng dùng công tắc tổng kết nối, giữ khả năng khôi phục.

## Lần đầu sử dụng và thao tác được phép

| Chính sách | Hành vi |
| --- | --- |
| Phê duyệt thủ công | Thành viên mới gửi đơn, quản trị viên phê duyệt mới thực thi được thao tác cần ủy quyền. |
| Phê duyệt thủ công + phê duyệt quy tắc | Sự kiện hiện tại khớp quy tắc đã bật thì cấp phạm vi quy tắc; người không khớp có thể gửi đơn. |
| Phê duyệt quy tắc | Thành viên mới chỉ khi sự kiện hiện tại khớp quy tắc mới nhận phạm vi quy tắc. |
| Không cần phê duyệt | Người dùng có thể gửi tin tới kết nối này nhận năng lực tìm kiếm, đăng ký theo dõi và tải xuống được kiểm soát, giao diện hiển thị cảnh báo rủi ro mở. |

Quy tắc lần đầu sử dụng có thể cấp tìm kiếm, đăng ký theo dõi, tải xuống, tác vụ hẹn giờ. Quy tắc lưu độc lập theo kết nối, mỗi quy tắc có tên, công tắc và hộp thoại sửa riêng. Điều kiện người dùng, nhóm, trò chuyện riêng chỉ cung cấp khi bộ điều hợp có thể xác minh từ sự kiện đã xác thực; không thể lấy nhóm hoặc tên người dùng phía máy khách truyền vào làm bằng chứng. QQ dùng hai điều kiện nhóm và người dùng, điền OpenID tương ứng.

Thành viên đã phê duyệt dùng theo quyền phê duyệt hiện tại, từ chối và vô hiệu hóa ưu tiên. Quy tắc không gỡ vô hiệu hóa, cũng không nâng thành viên thường thành quản trị viên. Tác vụ hẹn giờ ghi thành viên, phiên bản chính sách và quyền sở hữu tài khoản, khi tạo, thực thi và gửi kết quả đều kiểm tra lại; quyền, chính sách hoặc tài khoản thay đổi cần tạo lại trong phiên hợp lệ.

"Tự động tải sau tìm kiếm" chọn theo kết nối: tắt, quy tắc, tất cả. Quy tắc dùng điều kiện độc lập; tất cả áp dụng cho người tìm kiếm của kết nối này vẫn còn quyền tải. Sau khi khớp kết quả tìm kiếm sẽ tự chọn tốt nhất để tải, sau chuẩn bị xong và chờ khóa tác vụ, trước khi thực tế gửi trình tải sẽ kiểm tra lại quyền. Nâng cấp sẽ chuyển cài đặt `AUTO_DOWNLOAD_USER` cũ thành tùy chọn tải tự động của từng kết nối.

Quy tắc nhóm WeChat doanh nghiệp điền ID nhóm gốc, không thêm `group:`; Discord, Slack dùng ID kênh; người dùng VoceChat dùng `UID#số`, nhóm dùng ID số. Quy tắc chỉ định của VoceChat cần token callback chuyên dụng, có thể gửi qua `channel_token` hoặc `X-MoviePilot-Channel-Token`. API_TOKEN chung không cấp quyền sự kiện đáng tin trong quy tắc.

## Thông báo và quy tắc gửi

Phạm vi toàn cục vẫn bốn cài sẵn: chỉ người thao tác, chỉ quản trị viên, quản trị viên + người thao tác, mọi người dùng. Quản trị viên là danh tính thông báo của quản trị viên chính hệ thống; mọi người dùng vẫn bị ràng buộc tài khoản đã bật, địa chỉ liên kết và năng lực nền tảng, không có nghĩa tự phát sóng tới mọi thành viên nền tảng.

Mỗi quy tắc gửi chọn loại tin nhắn, đối tượng nhận và danh mục thông báo. Danh mục thông báo có thể chọn nhiều: thông báo quản trị viên, thông báo người thao tác, thông báo toàn thể người dùng; chọn trống dùng theo phạm vi toàn cục, không thể mở rộng khán giả toàn cục đã phân giải. Thông báo cá nhân chỉ có thể dùng địa chỉ liên kết của tài khoản đó hoặc đích tài khoản trong phạm vi cho phép, không thể bị quy tắc chuyển tới nhóm hoặc người dùng bên thứ ba. Web Push, AppPush tìm thiết bị đã ghép theo tài khoản chỉ định.

Mỗi loại tin nhắn toàn cục có thể cấu hình độc lập "khi không có người thao tác": quay về quản trị viên hoặc bỏ qua thông báo cá nhân, mặc định quay về quản trị viên. Chính sách này không hủy thông báo quản trị viên đã chọn rõ; tài khoản tồn tại nhưng không có địa chỉ liên kết, hoặc quyền sở hữu nghiệp vụ đã xác định không có đích khả dụng, sẽ bỏ qua trực tiếp.

Danh sách quy tắc hỗ trợ lọc theo tên, trạng thái bật, loại tin nhắn, loại đối tượng nhận, ID chính xác nền tảng hỗ trợ, phạm vi thông báo, cùng nhập, xóa sạch và chia sẻ. Lọc không sửa nội dung lưu cả nhóm hoặc chia sẻ, hủy sửa một mục không thay đổi quy tắc gốc.

Thời gian gửi thông báo của quy tắc gửi theo múi giờ hệ thống, gồm phút bắt đầu và kết thúc, hỗ trợ qua nửa đêm, thời gian bắt đầu kết thúc giống nhau nghĩa là cả ngày. Gửi thực tế phải đồng thời thỏa cửa sổ thời gian toàn cục và quy tắc; ngoài cửa sổ bỏ qua trực tiếp, không gửi bù chậm. Quy tắc khớp cùng đích hợp nhất theo cửa sổ hiệu lực; thử lại đang gửi dùng theo quy tắc đã đóng băng và phân đoạn đã xác nhận, chỉ thử lại phần chưa xác nhận.

## Phê duyệt thành viên, quản lý hàng loạt và liên kết tài khoản

Người dùng trong bot gửi "申请使用" (xin sử dụng), hoặc nhấn nút xin. Quản trị viên hệ thống đăng nhập web có thể thông qua, từ chối, vô hiệu hóa, khôi phục hoặc xóa bản ghi. Thao tác được phép cấp rõ theo thành viên, năng lực nghiệp vụ thường và có bật AI hay không tách biệt. Lệnh quản trị truyền thống vẫn yêu cầu quyền quản trị viên.

Bản ghi chờ phê duyệt, đã ủy quyền, từ chối và vô hiệu hóa đều có thể xóa, xóa bản ghi đã ủy quyền cần xác nhận lần hai. Xóa chỉ thu hồi ủy quyền đó và quyền tác vụ quy tắc phái sinh, giữ tài khoản nghiệp vụ, đăng ký theo dõi, tải xuống và lịch sử tác vụ. Xin lại nhận danh tính mới, không khôi phục liên kết và tác vụ cũ; cấm sử dụng lâu dài nên vô hiệu hóa thành viên.

Thông qua, từ chối, vô hiệu hóa và xóa hàng loạt tối đa một trăm mục. Thông qua hàng loạt chỉ cấp thành viên thường, và chọn rõ phạm vi thao tác lần này. Máy chủ kiểm tra từng trạng thái và phiên bản trong cùng giao dịch, bất kỳ xung đột nào trả 409, thay đổi cả lô và biên nhận phê duyệt cùng quay lui. Lưu phê duyệt thành công và biên nhận thực tế được gửi tới phản hồi riêng.

Dùng bot không yêu cầu tạo trước tài khoản đăng nhập web. Hệ thống lập quyền sở hữu nội bộ cho bản ghi nghiệp vụ, danh tính này không xuất hiện trong danh sách người dùng đăng nhập web, cũng không có mật khẩu hoặc PassKey. Liên kết tài khoản trong thông tin cá nhân có thể tạo mã liên kết dùng một lần trong năm phút, gửi `绑定账号 关联码` (liên kết tài khoản + mã) trong trò chuyện riêng bot đã xác minh. Tin nhắn nhóm và loại phiên chưa biết không tiêu thụ mã liên kết. ClawBot, SynologyChat hiện không thể xác minh phân loại trò chuyện riêng, không thể dùng quy trình mã liên kết bot, vẫn có thể phê duyệt thủ công.

Liên kết đồng thời xác minh danh tính hai phía, di chuyển đăng ký theo dõi, lịch sử đăng ký theo dõi và quyền sở hữu tải xuống thành viên đã xác nhận; bản ghi cũ chỉ có tên người dùng vẫn cần quản trị viên kiểm tra. Tác vụ đang thực thi hoặc xung đột đăng ký theo dõi giống nhau sẽ từ chối hợp nhất. Liên kết không thay phê duyệt, không gỡ vô hiệu hóa, sau liên kết quyền đồng thời bị ràng buộc tài khoản web và ủy quyền kênh.

## Danh tính, gửi và ranh giới tương thích

Danh tính cá nhân cách ly theo kết nối và ID người gửi nền tảng, nhóm và luồng chỉ dùng cho phiên và định tuyến trả lời. Ép trò chuyện riêng phải cung cấp một nền tảng, phiên bản và địa chỉ cá nhân; thất bại không thể quay về nhóm mặc định, phiên gần nhất hoặc phiên bản cùng tên khác. Lịch sử tải xuống truy vấn theo tài khoản bất biến, tác vụ hiện tại còn phải khớp trình tải, Hash và định danh gửi lần này, tên người dùng cũ không chứng minh quyền sở hữu.

Công cụ, tác nhân con, API nghiệp vụ và tác vụ hẹn giờ kiểm tra quyền hiện tại ở ranh giới thực thi, kết quả nền trước khi gửi kiểm tra lại. Yêu cầu nghiệp vụ bên ngoài đã gửi không thể tự thu hồi bằng vô hiệu hóa. Đầu vào plugin bắt đầu bằng dấu câu hoặc ký hiệu ASCII tiếp tục đi định tuyến độc lập; thành viên đã từ chối, vô hiệu hóa vẫn bị chặn, lệnh gạch chéo và tệp đính kèm không vòng qua quyền.

Cấu hình Notifications bản chính thức trong di chuyển thống nhất nhập trực tiếp kết nối và quy tắc cuối cùng; người nhận gửi không còn ngầm ủy quyền. Quyền nghiệp vụ đã phê duyệt của địa chỉ nhóm QQ và VoceChat cũ chuyển vào quy tắc nhóm của kết nối gốc. Tác vụ cũ thực thi bằng địa chỉ nhóm cần tạo lại từ nhóm tương ứng. Tải xuống và đăng ký theo dõi cũ bổ sung quyền sở hữu tài khoản theo tên người dùng cục bộ khớp duy nhất. Chi tiết nâng cấp thêm xem [nâng cấp ngoại tuyến](../channel-refactor/offline-upgrade.md) (tiếng Trung, tài liệu nhà phát triển).

App bản cũ có thể qua `/api/v1/system/setting/Notifications` đọc tham số có thể điền lại, thêm, sửa và xóa kênh. Trường nhạy cảm để trống giữ giá trị gốc. Danh mục thông báo chọn một đã bền vững và ảnh chụp Outbox đang gửi tiếp tục đọc được. Chúng là hợp đồng dữ liệu và giao diện công khai, trang cài đặt hiện tại không quay về biểu mẫu cũ.

## Ranh giới cơ sở dữ liệu và phát triển

Phần này là tài liệu nhà phát triển trong bản gốc (di chuyển cơ sở dữ liệu, ranh giới kiến trúc, mở rộng nền tảng kênh) và giữ tiếng Trung theo phân loại ở [README](README.md); xem bản gốc tại [../channel-authorization.md](../channel-authorization.md).
