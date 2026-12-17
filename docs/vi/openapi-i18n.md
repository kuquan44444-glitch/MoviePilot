# Phân loại và bản địa hóa mô tả OpenAPI

Tài liệu này ghi rõ phạm vi dịch của mô tả OpenAPI trong máy chủ MoviePilot, theo kiểm toán Việt hóa (khoảng 2.705 mô tả tiếng Trung duy nhất trong tài liệu OpenAPI đã sinh). Đếm lại tĩnh trên mã nguồn tại checkpoint này: 542 `summary` thao tác duy nhất trong `app/api`, 77 mô tả tham số duy nhất trong `app/api`, 3.073 mô tả trường duy nhất trong `app/schemas` (một phần không vào tài liệu đã sinh hoặc trùng nhau sau khi sinh, nên tổng tĩnh lớn hơn số đã sinh).

## Người dùng đọc — đã dịch

- **Tóm tắt thao tác (`summary`)**: chữ điều hướng quản trị viên đọc trong Swagger UI/ReDoc. Đã dịch đủ 542/542 sang tiếng Anh và tiếng Việt trong mục `openapi` của `app/locales/en-US.json` và `app/locales/vi-VN.json`, thuật ngữ thống nhất với giao diện (đăng ký theo dõi, trang nguồn, trình tải, thư viện media, máy chủ media, sắp xếp, lấy thông tin phim).
- **Mô tả `info` và mô tả thẻ (tag)** nếu có: đi cùng cơ chế.
- Cơ chế: điểm cuối tài liệu (`app/adapters/web/docs.py`) trả bản sao đã bản địa hóa theo ngôn ngữ yêu cầu (`LocaleHelper.localize_openapi`), không sửa tài liệu gốc đã đệm; tiếng Trung giản thể trả nguyên bản. Khóa chưa có bản dịch giữ nguyên văn (fallback), không mất chữ.

## Lập trình viên — loại trừ rõ ràng, không dịch

- **Mô tả trường Schema, tham số, thân yêu cầu và phản hồi**: hợp đồng API cho nhà phát triển, đồng thời tham gia sinh hợp đồng công cụ MCP/Agent. Giữ tiếng Trung gốc để tránh trôi hợp đồng; dịch chúng sẽ cần quy trình riêng kèm kiểm tra trôi MCP.
- **Tên thẻ, tên trường, khóa cấu hình, giá trị enum**: định danh máy đọc, không bao giờ dịch.
- **Nhật ký (log), prompt AI, khóa so khớp nguồn (`message_patterns.source`), khóa cấu hình**: không thuộc OpenAPI và không dịch trong mọi checkpoint; chỉ phần đích hiển thị mới được dịch.

## Còn sót theo phân loại

- Mô tả lập trình viên ở trên: cố ý loại trừ, không tính là thiếu dịch.
- Tóm tắt thao tác mới thêm trong tương lai: hiển thị tiếng Trung cho tới khi bổ sung khóa vào mục `openapi` của hai catalog; kiểm thử hồi quy trong `tests/integration/localization/test_locale_helper.py` chốt độ phủ hiện tại.
- Tài liệu hướng dẫn người dùng đầy đủ nằm ở Wiki chính thức: https://wiki.movie-pilot.org

## Trường hiển thị plugin và ngôn ngữ nền (checkpoint 7)

- **Trường `*_i18n` của plugin**: API plugin giữ nguyên trường gốc (`plugin_name`, `plugin_desc`, `plugin_label`, `history`, cùng `name`/`title`/`description`/`desc` ở các DTO phụ) và bổ sung trường song song `plugin_name_i18n`, `plugin_desc_i18n`, `plugin_label_i18n`, `history_i18n` (tương ứng `*_i18n` cho DTO phụ) chứa bản dịch theo ngôn ngữ yêu cầu; chưa có bản dịch thì bằng nguyên văn. Giao diện hiển thị ưu tiên `*_i18n`, tìm kiếm/lọc vẫn khớp cả nguyên văn lẫn bản dịch. Đây là thay đổi cộng thêm, không phá hợp đồng cũ; client cũ đọc trường gốc vẫn chạy nhưng thấy nguyên văn thay vì bản dịch như trước checkpoint 7, nên client hiển thị cần chuyển sang `*_i18n`.
- **Ngôn ngữ hệ thống cho thông báo nền**: cấu hình `SYSTEM_LOCALE` (`zh-CN`/`zh-TW`/`en-US`/`vi-VN`, mặc định `zh-CN`, sửa trong Cài đặt hệ thống hoặc biến môi trường) quyết định ngôn ngữ thông báo nền và chữ hệ thống khi không có ngữ cảnh yêu cầu; trong yêu cầu HTTP vẫn theo ngôn ngữ yêu cầu. Mẫu thông báo do người dùng tự định luôn được ưu tiên, không bị dịch đè.
- **Còn sót**: catalog `zh-TW` phía máy chủ chưa có mục `settings`/`notifications`/`openapi` đầy đủ như en/vi nên tóm tắt OpenAPI và một phần chữ máy chủ khi chọn zh-TW vẫn fallback tiếng Trung giản thể (đọc được, chưa phải phồn thể); bổ sung cần dịch riêng, không chuyển đổi cơ học.
