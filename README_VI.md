# MoviePilot

[简体中文](README.md) | [English](README_EN.md) | Tiếng Việt

![GitHub Repo stars](https://img.shields.io/github/stars/jxxghp/MoviePilot?style=for-the-badge)
![GitHub forks](https://img.shields.io/github/forks/jxxghp/MoviePilot?style=for-the-badge)
![GitHub contributors](https://img.shields.io/github/contributors/jxxghp/MoviePilot?style=for-the-badge)
![GitHub repo size](https://img.shields.io/github/repo-size/jxxghp/MoviePilot?style=for-the-badge)
![GitHub issues](https://img.shields.io/github/issues/jxxghp/MoviePilot?style=for-the-badge)
![Docker Pulls](https://img.shields.io/docker/pulls/jxxghp/moviepilot?style=for-the-badge)
![Docker Pulls V2](https://img.shields.io/docker/pulls/jxxghp/moviepilot-v2?style=for-the-badge)
![Docker Pulls V3](https://img.shields.io/docker/pulls/jxxghp/moviepilot-v3?style=for-the-badge)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20Synology-blue?style=for-the-badge)

Được thiết kế lại dựa trên một phần mã nguồn của [NAStool](https://github.com/NAStool/nas-tools), tập trung vào nhu cầu tự động hóa cốt lõi, giảm sự cố đồng thời dễ mở rộng và bảo trì hơn.

# Chỉ dùng cho học tập và trao đổi, vui lòng không quảng bá dự án này trên bất kỳ nền tảng nào tại Trung Quốc đại lục!

Kênh phát hành: https://t.me/moviepilot_channel

> Bản dịch tiếng Việt bám theo `README.md` gốc tại phiên bản v3.3.6. Khi có khác biệt, bản gốc tiếng Trung là chuẩn.

## Tính năng chính

- Tập trung vào quy trình tự động hóa phim/truyền hình cốt lõi: đăng ký theo dõi, tìm kiếm, tải xuống, sắp xếp, lấy thông tin phim, làm mới thư viện media và thông báo.
- Tách riêng giao diện và máy chủ: máy chủ dùng FastAPI, giao diện dùng Vue 3, ranh giới triển khai và mở rộng rõ ràng hơn.
- Hỗ trợ kết hợp trình tải, máy chủ media, nguồn metadata, kênh thông báo, plugin, quy trình và AI Agent.
- Giới thiệu tính năng đầy đủ hơn, ảnh chụp màn hình và lối vào sử dụng xem tại trang chủ: https://movie-pilot.org

## Cài đặt và sử dụng

Khuyến nghị ưu tiên triển khai bằng Docker. V3 dùng ảnh riêng `jxxghp/moviepilot-v3`, V2 và các ảnh cũ giữ nguyên tên. Ví dụ Compose, biến môi trường, ánh xạ thư mục và cách nâng cấp lấy Wiki chính thức làm chuẩn:

- Wiki chính thức: https://wiki.movie-pilot.org
- Tổng quan thay đổi từ V2 lên V3: [docs/v2-to-v3-overview.md](docs/v2-to-v3-overview.md) (tiếng Trung)
- Hướng dẫn triển khai PostgreSQL: [docs/vi/postgresql-setup.md](docs/vi/postgresql-setup.md)
- Tài liệu tiếng Việt trong kho này: [docs/vi/README.md](docs/vi/README.md)

Cũng có thể dùng CLI cục bộ để cài đặt và quản lý MoviePilot ở chế độ mã nguồn:

```shell
curl -fsSL https://raw.githubusercontent.com/jxxghp/MoviePilot/v3/scripts/bootstrap-local.sh | bash
```

Sau khi cài đặt, dùng lệnh `moviepilot` để khởi tạo, khởi động, dừng, cập nhật và xem cấu hình. Lệnh đầy đủ xem [docs/cli.md](docs/cli.md) (tiếng Trung).

## Agent

1. MoviePilot có sẵn khả năng trợ lý thông minh: sau khi cấu hình mô hình, có thể dùng ngôn ngữ tự nhiên gọi công cụ hệ thống để hỗ trợ tìm kiếm, đăng ký theo dõi, tải xuống, sắp xếp, xử lý sự cố và các tác vụ quản trị khác.
2. Các trợ lý khác có thể nhập thư mục `skills/` của kho này để có khả năng vận hành MoviePilot; môi trường hỗ trợ CLI `skills` có thể dùng:

   ```shell
   npx skills add https://github.com/jxxghp/MoviePilot
   ```

   Danh sách Skills tích hợp sẵn xem [skills/](skills/), Skill tùy chỉnh tham khảo [skills/create-moviepilot-skill/SKILL.md](skills/create-moviepilot-skill/SKILL.md).
3. Các ứng dụng MCP khác có thể gọi công cụ qua điểm cuối MCP `/api/v1/mcp` của MoviePilot; cách xác thực, cấu hình ứng dụng và API công cụ xem [docs/mcp-api.md](docs/mcp-api.md) (tiếng Trung).

## Tham gia phát triển

Trước khi phát triển, hãy đọc quy tắc của kho và hướng dẫn môi trường cục bộ, giữ thay đổi tập trung và kiểm thử đạt rồi mới gửi PR. Lối vào thường dùng:

- Lối vào quy tắc tài liệu: [docs/rules/README.md](docs/rules/README.md)
- Môi trường phát triển và chạy mã nguồn cục bộ: [docs/development-setup.md](docs/development-setup.md)
- Hướng dẫn kiểm thử: [docs/testing.md](docs/testing.md)
- Thể hiện lưu trữ, tương thích API/plugin và di chuyển/quay lui: [docs/storage-instances.md](docs/storage-instances.md)
- Yêu cầu tích hợp API trang nguồn của MoviePilot: [docs/site-api-integration.md](docs/site-api-integration.md), dành cho nhà phát triển trang nguồn, gồm khả năng giao diện, xác thực, trường dữ liệu và yêu cầu nghiệm thu liên kết.
- Thu thập thích ứng trang nguồn mới và gửi Feature Request: [MoviePilot-Site-Collector](https://github.com/jxxghp/MoviePilot-Site-Collector/blob/main/docs/site-adapter-capture.md)
- Tải trình thu thập trang nguồn: [Release độc lập](https://github.com/jxxghp/MoviePilot-Site-Collector/releases/latest), chỉ tăng phiên bản khi trình thu thập thay đổi.
- Tài liệu REST API: https://api.movie-pilot.org
- Hướng dẫn phát triển plugin: https://wiki.movie-pilot.org/zh/plugindev

## Dự án liên quan

- [MoviePilot-Frontend](https://github.com/jxxghp/MoviePilot-Frontend)
- [MoviePilot-Resources](https://github.com/jxxghp/MoviePilot-Resources)
- [MoviePilot-Plugins](https://github.com/jxxghp/MoviePilot-Plugins)
- [MoviePilot-Server](https://github.com/jxxghp/MoviePilot-Server)
- [MoviePilot-Rust](https://github.com/jxxghp/MoviePilot-Rust)
- [MoviePilot-Wiki](https://github.com/jxxghp/MoviePilot-Wiki)
- [MoviePilot-App](https://github.com/jxxghp/MoviePilot-App)

## Tuyên bố miễn trừ

- Phần mềm này chỉ dùng cho học tập và trao đổi; không ai được dùng phần mềm này cho mục đích thương mại, không ai được dùng cho hoạt động vi phạm pháp luật; phần mềm không biết hành vi của người dùng, mọi trách nhiệm do người dùng chịu.
- Mã nguồn phần mềm là mã nguồn mở; sửa đổi dựa trên mã nguồn mở và cố ý loại bỏ các giới hạn liên quan khiến phần mềm bị phân phối, lan truyền và gây sự cố trách nhiệm thì người sửa đổi và phát hành mã phải chịu toàn bộ trách nhiệm; không khuyến nghị né tránh hoặc sửa đổi cơ chế xác thực người dùng rồi công khai phát hành.
- Dự án này không nhận quyên góp, không đăng trang thông tin quyên góp ở bất cứ đâu; bản thân phần mềm không thu phí và không cung cấp bất kỳ dịch vụ thu phí nào, vui lòng phân biệt kỹ để tránh bị lừa.

## Người đóng góp

<a href="https://github.com/jxxghp/MoviePilot/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=jxxghp/MoviePilot" />
</a>
