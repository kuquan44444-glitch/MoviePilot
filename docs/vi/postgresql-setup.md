# Hướng dẫn cấu hình cơ sở dữ liệu PostgreSQL

> Bản dịch tiếng Việt của [../postgresql-setup.md](../postgresql-setup.md) (v3.3.6). Khi có khác biệt, bản gốc là chuẩn. Ví dụ nhật ký giữ nguyên văn gốc để đối chiếu khi vận hành.

MoviePilot hiện hỗ trợ cơ sở dữ liệu PostgreSQL, bạn có thể chọn dùng SQLite hoặc PostgreSQL theo nhu cầu.

## Tùy chọn cấu hình

### 1. Chọn loại cơ sở dữ liệu

Đặt trong tệp `config/app.env`:

```bash
# Dùng SQLite (mặc định)
DB_TYPE=sqlite

# Dùng PostgreSQL
DB_TYPE=postgresql
```

### 2. Tham số cấu hình PostgreSQL

Khi `DB_TYPE=postgresql`, các cấu hình sau có hiệu lực:

```bash
# Địa chỉ máy chủ PostgreSQL
DB_POSTGRESQL_HOST=localhost

# Cổng PostgreSQL; dùng Unix Socket có thể để trống
DB_POSTGRESQL_PORT=5432

# Tên cơ sở dữ liệu PostgreSQL
DB_POSTGRESQL_DATABASE=moviepilot

# Tên người dùng PostgreSQL
DB_POSTGRESQL_USERNAME=moviepilot

# Mật khẩu PostgreSQL
DB_POSTGRESQL_PASSWORD=your-password

# Kích thước nhóm kết nối PostgreSQL
DB_POSTGRESQL_POOL_SIZE=20

# Số lượng tràn nhóm kết nối PostgreSQL
DB_POSTGRESQL_MAX_OVERFLOW=30
```

### 3. Kết nối Unix Socket

Nếu PostgreSQL mở qua Unix Socket, có thể đặt `DB_POSTGRESQL_HOST` thành thư mục ổ cắm.

```bash
DB_TYPE=postgresql
DB_POSTGRESQL_HOST=/var/run/postgresql
DB_POSTGRESQL_PORT=
DB_POSTGRESQL_DATABASE=moviepilot
DB_POSTGRESQL_USERNAME=moviepilot
DB_POSTGRESQL_PASSWORD=your-password
```

Nếu cần chỉ định rõ cổng ổ cắm, cũng có thể giữ `DB_POSTGRESQL_PORT`, chương trình sẽ tạo URL PostgreSQL có tham số truy vấn `host=/path/to/socket`.

## Triển khai Docker

### Dùng PostgreSQL bên ngoài

Nếu bạn muốn dùng dịch vụ PostgreSQL bên ngoài:

1. Bảo đảm dịch vụ PostgreSQL bên ngoài đã khởi động và truy cập được
2. Đặt biến môi trường trỏ tới dịch vụ bên ngoài:
```bash
DB_TYPE=postgresql
DB_POSTGRESQL_HOST=your-postgresql-host
DB_POSTGRESQL_PORT=5432
DB_POSTGRESQL_DATABASE=moviepilot
DB_POSTGRESQL_USERNAME=your-username
DB_POSTGRESQL_PASSWORD=your-password
```

## Di chuyển dữ liệu

### Từ SQLite sang PostgreSQL (lấy thao tác trên Windows làm ví dụ)

1. Tắt chế độ WAL của SQLite (nếu trước đó đã bật), đồng thời tắt MoviePilot
2. Sao lưu tệp cơ sở dữ liệu SQLite hiện có (`config/user.db`)
3. Sửa cấu hình thành PostgreSQL theo yêu cầu trên
4. Lưu ý, vì SQLite và PostgreSQL định nghĩa loại của một số trường khác nhau (ví dụ loại `json`), đừng qua `user.db` trực tiếp tạo cấu trúc bảng trên cơ sở dữ liệu trống ở giai đoạn di chuyển, mà nên theo yêu cầu tiếp theo qua khởi tạo của MoviePilot tự động tạo cấu trúc bảng đúng, chỉ trong trường hợp này công cụ di chuyển mới xử lý đúng loại dữ liệu
5. Khởi động ứng dụng, để MoviePilot tự động tạo cấu trúc bảng, xác nhận tạo xong rồi tắt MoviePilot
6. Dùng câu SQL sau dọn dữ liệu mọi bảng đã khởi tạo xong, chỉ giữ cấu trúc bảng, tránh dữ liệu khởi tạo mặc định cản trở di chuyển
```sql
TRUNCATE TABLE agentchat, agenttask, alembic_version, downloadfailure, downloadfiles, downloadhistory, mediaserveritem, message, passkey, plugindata, site, siteicon, sitestatistic, siteuserdata, subscribe, subscribehistory, systemconfig, transferhistory, "user", userconfig, workflow RESTART IDENTITY CASCADE;
```
6. Cài Java 21 hoặc phiên bản mới hơn, đồng thời tải gói jar v4 trong dimitri/pgloader, tức `pgloader.jar`
7. Tạo tệp `migrate.load` và sửa nội dung như sau, lưu ý: tham chiếu đường dẫn tệp `.db` cục bộ trên Windows cần 3 dấu gạch chéo; bảng `userrequest` đã bị loại bỏ, là tàn dư giai đoạn v1, tệp cấu hình dưới đây sẽ tự động loại bỏ
```
LOAD DATABASE
     FROM sqlite:///X:/path/to/user.db
     INTO postgresql://moviepilot:your-password@host:5432/moviepilot

WITH
     data only,
     reset sequences

EXCLUDING TABLE NAMES LIKE 'userrequest'

SET work_mem TO '16MB',
    maintenance_work_mem TO '512MB'

CAST
     type integer to boolean when (= precision 1)
;
```
8. Dùng `java --enable-native-access=ALL-UNNAMED -jar .\pgloader.jar .\migrate.load` khởi động di chuyển. Trong quá trình di chuyển có thể sinh nhiều cảnh báo và lỗi, chủ yếu liên quan chỉ mục mồ côi `idx__PRIMARY`, dạng `WARN  [main] pgloader.core - Primary Keys failed (skipping): ERROR: index "idx__PRIMARY" does not belong to table "plugindata"` kèm thông tin vị trí
9. Dọn chỉ mục mồ côi: `DROP INDEX IF EXISTS "idx__PRIMARY";`
10. Sửa số phiên bản Alembic: `UPDATE alembic_version SET version_num = 'd58298a0879f';`
11. Vì nguyên lý chuỗi tự tăng của SQLite và PostgreSQL khác nhau, nhập trực tiếp sẽ xung đột, cần cập nhật thủ công chuỗi tự tăng, thực thi:
```sql
-- Kịch bản sửa chuỗi tự tăng PostgreSQL của MoviePilot
-- Mục đích: sửa xung đột ID tự tăng sau khi di chuyển từ SQLite sang PostgreSQL
-- Bối cảnh vấn đề:
--   AUTOINCREMENT của SQLite không dựa đối tượng chuỗi độc lập, hàng dữ liệu mang giá trị id cụ thể vào PostgreSQL.
--   Nhưng PostgreSQL dùng Sequence độc lập (ví dụ plugindata_id_seq) tạo ID mới.
--   Sau di chuyển Sequence vẫn dừng ở giá trị đầu (ví dụ 1), mà bảng đã có dữ liệu id=10186,
--   khiến chèn mới báo "duplicate key value violates unique constraint".
-- Thời điểm thực thi:
--   1. Sau khi di chuyển xong, trước khi ứng dụng khởi động (bắt buộc)
--   2. Khi vận hành báo xung đột khóa chính (khẩn cấp)
--   3. Sau khi khôi phục dữ liệu từ sao lưu (khuyến nghị)
-- Giải thích an toàn:
--   Kịch bản này chỉ đọc id lớn nhất trong bảng và điều chỉnh chuỗi, không sửa hàng dữ liệu nào, thực thi lặp được.

DO $$
DECLARE
    rec RECORD;
    seq_name TEXT;
    max_id BIGINT;
    tbl_full TEXT;
    fix_count INT := 0;
    err_count INT := 0;
BEGIN
    RAISE NOTICE 'Bắt đầu quét chuỗi tự tăng dưới public schema...';

    -- Duyệt mọi cột có chuỗi tự tăng dưới public schema
    -- Qua pg_get_serial_sequence() lấy trực tiếp tên chuỗi, không dựa pg_depend, tương thích tốt
    FOR rec IN
        SELECT
            n.nspname AS schema_name,
            c.relname AS table_name,
            a.attname AS column_name
        FROM pg_class c
        JOIN pg_namespace n ON c.relnamespace = n.oid
        JOIN pg_attribute a ON a.attrelid = c.oid
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'                    -- Chỉ xử lý bảng thường, loại trừ khung nhìn/bảng hệ thống
          AND a.attnum > 0                       -- attnum <= 0 là cột ẩn hệ thống
          AND NOT a.attisdropped                 -- Loại trừ cột đã xóa nhưng chưa dọn
          AND c.relname NOT LIKE 'pg_%'          -- Loại trừ bảng hệ thống PostgreSQL
          AND c.relname NOT LIKE 'sql_%'
          AND pg_get_serial_sequence(
                quote_ident(n.nspname) || '.' || quote_ident(c.relname),
                a.attname
              ) IS NOT NULL                      -- Chỉ giữ cột thật sự có chuỗi tự tăng liên kết
        ORDER BY c.relname, a.attname
    LOOP
        BEGIN
            -- Dựng tên bảng có tiền tố schema, quote_ident tự xử lý từ khóa như user
            tbl_full := quote_ident(rec.schema_name) || '.' || quote_ident(rec.table_name);

            -- Lấy giá trị lớn nhất hiện tại của cột. COALESCE xử lý bảng trống (không dữ liệu trả 0)
            EXECUTE format('SELECT COALESCE(MAX(%I), 0) FROM %s', rec.column_name, tbl_full)
                INTO max_id;

            -- Lấy tên đầy đủ của chuỗi (gồm schema)
            seq_name := pg_get_serial_sequence(tbl_full, rec.column_name);

            -- Đặt lại chuỗi:
            --   Tham số 1: tên chuỗi
            --   Tham số 2: giá trị đặt lại (max_id + 1, bảng trống là 1)
            --   Tham số 3: is_called = false, nghĩa nextval() lần sau trả trực tiếp giá trị này, không tăng nữa
            -- Hiệu quả: INSERT tiếp theo lấy id đúng là giá trị nhỏ nhất chưa dùng trong bảng
            PERFORM setval(seq_name, max_id + 1, false);

            RAISE NOTICE 'Đã sửa: %.% (cột %) -> chuỗi % đặt thành % (id lớn nhất trong bảng = %)',
                rec.schema_name, rec.table_name, rec.column_name,
                seq_name, max_id + 1, max_id;
            fix_count := fix_count + 1;

        EXCEPTION WHEN OTHERS THEN
            -- Ngoại lệ một bảng không chặn toàn bộ quy trình, ghi lại rồi tiếp tục bảng sau
            RAISE NOTICE 'Bỏ qua %.%: %', rec.schema_name, rec.table_name, SQLERRM;
            err_count := err_count + 1;
        END;
    END LOOP;

    RAISE NOTICE 'Hoàn thành. Đã sửa % chuỗi, bỏ qua/lỗi % chuỗi.', fix_count, err_count;
END $$;

-- Kiểm chứng: xem giá trị hiện tại mọi chuỗi, xác nhận last_value lớn hơn id lớn nhất của bảng tương ứng
SELECT
    sequencename,
    last_value
FROM pg_sequences
WHERE schemaname = 'public'
ORDER BY sequencename;
```
12. Khởi động MoviePilot, nếu di chuyển thành công, bạn sẽ thấy trong nhật ký thông tin tương tự dưới đây (nhật ký gốc tiếng Trung):
```
INFO:    [moviepilot] 5b3355c964bb_2_2_0.py - 发现 21 个表需要检查序列
INFO:    [moviepilot] a946dae52526_2_2_1.py - 开始PostgreSQL数据库userid字段迁移...
INFO:    [moviepilot] a946dae52526_2_2_1.py - PostgreSQL数据库userid字段迁移完成
INFO:    [moviepilot] 41ef1dd7467c_2_2_2.py - SystemConfig 表去重操作已完成。
INFO:     Started server process [129]
```

### Từ PostgreSQL sang SQLite

1. Xuất dữ liệu PostgreSQL
2. Sửa cấu hình thành SQLite
3. Khởi động ứng dụng, bảng cơ sở dữ liệu tự động tạo
4. Nhập dữ liệu vào SQLite

## Sao lưu dữ liệu

### Sao lưu dữ liệu PostgreSQL

Dữ liệu PostgreSQL lưu trong thư mục `${CONFIG_DIR}/postgresql/`, bạn có thể sao lưu bằng cách sau:

#### 1. Sao lưu cấp tệp
```bash
# Sao lưu toàn bộ thư mục dữ liệu PostgreSQL
tar -czf postgresql_backup_$(date +%Y%m%d_%H%M%S).tar.gz config/postgresql/
```

#### 2. Sao lưu cấp cơ sở dữ liệu
```bash
# Vào hộp chứa
docker exec -it moviepilot bash

# Dùng pg_dump sao lưu
pg_dump -h localhost -U moviepilot -d moviepilot > /config/moviepilot_backup.sql

# Hoặc dùng pg_dumpall sao lưu mọi cơ sở dữ liệu
pg_dumpall -h localhost -U moviepilot > /config/all_databases_backup.sql
```

#### 3. Khôi phục dữ liệu
```bash
# Khôi phục một cơ sở dữ liệu
psql -h localhost -U moviepilot -d moviepilot < /config/moviepilot_backup.sql

# Khôi phục mọi cơ sở dữ liệu
psql -h localhost -U moviepilot < /config/all_databases_backup.sql
```

## Tối ưu hiệu năng

### Khuyến nghị tối ưu PostgreSQL

1. **Cấu hình nhóm kết nối**:
   - Điều chỉnh `DB_POSTGRESQL_POOL_SIZE` theo tải ứng dụng
   - Đặt `DB_POSTGRESQL_MAX_OVERFLOW` phù hợp

2. **Cấu hình cơ sở dữ liệu**:
   - Điều chỉnh `shared_buffers`
   - Cấu hình `work_mem`
   - Đặt `maintenance_work_mem` phù hợp

3. **Tối ưu chỉ mục**:
   - Thêm chỉ mục cho trường truy vấn thường dùng
   - Định kỳ thực thi `VACUUM` và `ANALYZE`

## Xử lý sự cố

### Vấn đề thường gặp

1. **Kết nối thất bại**:
   - Kiểm tra dịch vụ PostgreSQL đã khởi động chưa
   - Kiểm chứng tham số kết nối đúng chưa
   - Xác nhận cài đặt mạng và tường lửa

2. **Vấn đề quyền**:
   - Bảo đảm người dùng có đủ quyền cơ sở dữ liệu
   - Kiểm tra cấu hình `pg_hba.conf`

3. **Vấn đề hiệu năng**:
   - Giám sát sử dụng nhóm kết nối
   - Kiểm tra nhật ký truy vấn chậm
   - Tối ưu cấu hình cơ sở dữ liệu

### Xem nhật ký

Nhật ký liên quan PostgreSQL xem tại vị trí sau:

- Hộp chứa Docker: `${CONFIG_DIR}/postgresql/logs/`
- Nhật ký hệ thống: `journalctl -u postgresql`

## Lưu ý

1. **Tương thích**: PostgreSQL hỗ trợ từ MoviePilot v2.0
2. **Sao lưu**: khuyến nghị định kỳ sao lưu cơ sở dữ liệu
3. **Phiên bản**: khuyến nghị dùng PostgreSQL 12 hoặc cao hơn
4. **Bộ ký tự**: bảo đảm dùng bộ ký tự UTF-8

## Hỗ trợ kỹ thuật

Nếu gặp vấn đề, vui lòng:

1. Xem nhật ký ứng dụng
2. Kiểm tra nhật ký PostgreSQL
3. Báo cáo vấn đề trong GitHub Issues
