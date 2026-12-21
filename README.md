# VAG Law Platform

Nền tảng nghiên cứu pháp lý dựa trên **Visual Augmented Generation (VAG)**: tải văn bản pháp
luật dạng scan (PDF/ảnh), trích xuất Chương/Điều/Khoản/Điểm bằng mô hình thị giác của OpenAI,
lập chỉ mục vector trên Pinecone và trả lời câu hỏi kèm trích dẫn có thể kiểm chứng bằng ảnh
trang gốc.

> Kết quả là tài liệu hỗ trợ nghiên cứu, không phải ý kiến pháp lý cuối cùng. Trạng thái hiệu
> lực của văn bản phải được chuyên viên xác minh từ nguồn chính thức.

## Kiến trúc

```
Trình duyệt ──► Next.js (vag-law-platform-fe)
                  └─ /api/v1/* proxy ──► FastAPI (vag-law-platform-be)
                                            ├─ PostgreSQL: người dùng, văn bản, nhật ký, lịch sử truy vấn
                                            ├─ S3: file gốc và ảnh từng trang
                                            ├─ OpenAI: trích xuất trang (vision), embedding, trả lời
                                            └─ Pinecone: vector theo namespace từng người dùng
```

Luồng xử lý một văn bản:

1. `POST /api/v1/documents` kiểm tra file (đọc được, không quá `MAX_DOCUMENT_PAGES` trang),
   lưu lên S3, tạo bản ghi `uploaded` và chạy xử lý nền.
2. Từng trang được render thành PNG (PyMuPDF, tối đa `VAG_MAX_PAGE_PIXELS`), lưu lên S3 và gửi
   cho mô hình vision để trích xuất cấu trúc pháp lý và metadata. Các trang chạy song song có giới
   hạn, tự thử lại khi OpenAI lỗi tạm thời; kết quả từng trang được lưu lại để lần xử lý sau dùng
   tiếp.
3. Nội dung được chia đoạn, tạo embedding và đẩy lên Pinecone (chỉ cấu trúc, không có nội dung);
   nội dung đoạn nằm trong bảng `document_chunks`. Văn bản chuyển sang `ready`, hoặc `failed` kèm
   lý do ngắn và có thể **xử lý lại**. Văn bản đang chờ mà không tiến triển quá
   `VAG_STALE_AFTER_MINUTES` phút được báo là bị treo và cũng xử lý lại hoặc xóa được.
4. Khi truy vấn, hệ thống lọc văn bản theo phạm vi (hồ sơ, trạng thái và mốc hiệu lực, đọc từ
   PostgreSQL), tìm kiếm ngữ nghĩa, ưu tiên khớp chính xác số hiệu/Điều/Khoản/Điểm, rồi gửi bằng
   chứng cùng ảnh trang gốc cho mô hình. Mỗi căn cứ pháp lý phải dẫn tới bằng chứng đã truy xuất;
   căn cứ không đối chiếu được chuyển sang mục "điểm cần xác minh".

Sửa metadata (trạng thái hiệu lực, ngày, số hiệu...) chỉ cập nhật PostgreSQL, không lập chỉ mục
lại. Trường do người dùng sửa hoặc xóa không bị bước trích xuất ghi đè.

## Cấu trúc thư mục

| Thư mục                | Nội dung                                                      |
| ---------------------- | ------------------------------------------------------------- |
| `vag-law-platform-be/` | API FastAPI, SQLAlchemy (async) + Alembic, pipeline VAG, test |
| `vag-law-platform-fe/` | Ứng dụng Next.js 16 (App Router, React 19, Tailwind CSS 4)    |
| `.github/workflows/`   | CI: lint, kiểm tra format, type check, test, migration, build |

## Yêu cầu

- Python 3.12, Node.js 22, PostgreSQL (CI dùng bản 16)
- Khóa API OpenAI, một index Pinecone có dimension khớp `OPENAI_EMBEDDING_DIMENSION` (mặc định
  1536; nên dùng metric cosine) và một bucket S3, hoặc dịch vụ tương thích S3 qua
  `S3_ENDPOINT_URL`

## Chạy backend

```bash
cd vag-law-platform-be
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # điền thông tin DB, OpenAI, Pinecone, S3
alembic upgrade head          # tạo/cập nhật schema
uvicorn app.main:app --reload --port 8000
```

Tài liệu API (OpenAPI) có tại <http://localhost:8000/docs>. Kiểm tra sức khỏe:
`GET /health/live` (tiến trình đang chạy) và `GET /health/ready` (kết nối được database).

### Cấu hình chính (`.env`)

| Biến                                                              | Ý nghĩa                                                                               |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `SECRET_KEY`                                                      | Khóa ký JWT, tối thiểu 32 ký tự                                                       |
| `ENVIRONMENT`, `LOG_LEVEL`, `DEBUG`                               | `production` tắt `/docs`; `DEBUG=true` in toàn bộ SQL kèm tham số, chỉ dùng khi debug |
| `CORS_ORIGINS`                                                    | Origin được phép, phân cách bằng dấu phẩy (không cần khi đi qua proxy Next.js)        |
| `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, `POSTGRES_DATABASE`   | Kết nối PostgreSQL                                                                    |
| `DB_SSL_MODE`, `DB_SSL_ROOT_CERT`                                 | `disable`/`prefer`/`require`/`verify-ca`/`verify-full`; file CA tùy chọn để xác thực  |
| `OPENAI_API_KEY`, `OPENAI_VISION_MODEL`, `OPENAI_EMBEDDING_MODEL` | Mô hình trích xuất/trả lời và embedding                                               |
| `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`                         | Index Pinecone                                                                        |
| `AWS_REGION`, `S3_BUCKET_NAME`, `S3_ENDPOINT_URL`                 | Lưu trữ file; để trống `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` khi dùng IAM role  |
| `S3_PUBLIC_ENDPOINT_URL`                                          | Endpoint dùng để ký URL tải về cho trình duyệt, nếu khác `S3_ENDPOINT_URL`            |
| `S3_SERVER_SIDE_ENCRYPTION`                                       | Mặc định `AES256`; để trống nếu dịch vụ S3 không hỗ trợ                               |
| `MAX_UPLOAD_SIZE_MB`, `MAX_DOCUMENT_PAGES`                        | Giới hạn dung lượng và số trang mỗi file                                              |
| `MAX_PENDING_DOCUMENTS_PER_USER`                                  | Số văn bản đang chờ xử lý tối đa của một người dùng                                   |
| `VAG_PAGE_CONCURRENCY`, `VAG_MAX_CONCURRENT_DOCUMENTS`            | Số trang song song mỗi văn bản, số văn bản xử lý cùng lúc mỗi tiến trình              |
| `VAG_STALE_AFTER_MINUTES`                                         | Sau bao lâu không tiến triển thì văn bản được coi là bị treo                          |
| `VAG_*` khác                                                      | DPI render, kích thước ảnh trang, số nguồn, kích thước đoạn, batch embedding          |

Danh sách đầy đủ nằm trong `vag-law-platform-be/.env.example` và `app/core/config.py`.

## Chạy frontend

```bash
cd vag-law-platform-fe
npm ci
echo "BACKEND_INTERNAL_URL=http://localhost:8000" > .env.local
npm run dev                   # http://localhost:3000
```

Trình duyệt chỉ gọi `/api/v1/*` trên chính Next.js; route proxy chuyển tiếp sang
`BACKEND_INTERNAL_URL`, nên backend không cần mở ra internet. Token đăng nhập được proxy giữ trong
cookie httpOnly `vag_session` (JavaScript không đọc được); cookie có cờ Secure khi truy cập qua
HTTPS, hoặc theo `SESSION_COOKIE_SECURE`. Đăng xuất thu hồi mọi phiên của tài khoản. Proxy từ
chối request lớn hơn `MAX_UPLOAD_SIZE_MB` (đặt giống backend) và stream body thay vì nạp vào bộ
nhớ.

## Kiểm tra chất lượng

Backend:

```bash
cd vag-law-platform-be
ruff check . && ruff format --check .
mypy app tests
pytest                                     # unit test
VAG_TEST_DATABASE=vag_test pytest          # thêm test API trên PostgreSQL
```

Test API **xóa và tạo lại toàn bộ bảng**, nên chỉ chạy khi `VAG_TEST_DATABASE` trỏ tới một
database dùng riêng cho test. Kết nối lấy từ `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASS` (mặc
định `localhost:5432`, user và mật khẩu `test`). S3, Pinecone và OpenAI được giả lập.

Frontend:

```bash
cd vag-law-platform-fe
npm run format:check   # npm run format để tự định dạng
npm run lint
npm test               # Vitest
npm run build
```

CI trên GitHub Actions chạy các bước trên cho mỗi pull request, kèm `alembic upgrade head`,
`alembic check` và `alembic downgrade base` trên PostgreSQL thật.

## Docker

```bash
docker build -t vag-law-be vag-law-platform-be
docker build -t vag-law-fe vag-law-platform-fe
```

Image backend không tự chạy migration: hãy chạy `alembic upgrade head` (ví dụ bằng một task
riêng dùng cùng image) trước khi khởi động phiên bản mới. Image frontend cần biến
`BACKEND_INTERNAL_URL` lúc chạy. Cả hai image có `HEALTHCHECK`.

## API chính

| Phương thức | Đường dẫn                                        | Mô tả                                                      |
| ----------- | ------------------------------------------------ | ---------------------------------------------------------- |
| `POST`      | `/api/v1/auth/register`, `/api/v1/auth/login`    | Đăng ký; đăng nhập bằng OAuth2 password form, trả về JWT   |
| `POST`      | `/api/v1/auth/logout`                            | Thu hồi mọi token đã cấp cho tài khoản                     |
| `GET`       | `/api/v1/auth/me`                                | Người dùng hiện tại                                        |
| `POST`      | `/api/v1/documents`                              | Tải PDF/PNG/JPEG/WebP kèm metadata pháp lý                 |
| `GET`       | `/api/v1/documents`, `/api/v1/documents/{id}`    | Danh sách (`?status=`, `limit` ≤ 500, `offset`), chi tiết  |
| `PATCH`     | `/api/v1/documents/{id}`                         | Sửa metadata, không lập chỉ mục lại                        |
| `POST`      | `/api/v1/documents/{id}/reprocess`               | Xử lý lại văn bản bị lỗi hoặc bị treo                      |
| `GET`       | `/api/v1/documents/{id}/download`                | URL tải file gốc (presigned)                               |
| `DELETE`    | `/api/v1/documents/{id}`                         | Xóa vector, file S3 và bản ghi; lỗi giữa chừng thì gọi lại |
| `POST`      | `/api/v1/queries`                                | Hỏi đáp có căn cứ                                          |
| `GET`       | `/api/v1/queries/history`                        | Lịch sử truy vấn                                           |
| `GET`       | `/api/v1/activities`, `/api/v1/activities/stats` | Nhật ký hoạt động, số liệu tổng quan                       |

Mỗi người dùng chỉ thấy văn bản, vector (namespace Pinecone `user-<id>`) và lịch sử của mình.

## Bảo mật và giới hạn hiện tại

- Ảnh từng trang và nội dung trích xuất được gửi tới OpenAI (Responses API với `store=false`).
  Mức bảo mật của văn bản (kể cả "đặc quyền") hiện chỉ là nhãn, chưa chặn việc gửi đi. Nội dung
  đoạn không còn lưu trong Pinecone mà nằm trong PostgreSQL.
- Xử lý văn bản chạy bằng background task trong tiến trình API, có giới hạn số văn bản đồng thời.
  Văn bản bị gián đoạn được đánh dấu lỗi hoặc bị treo và có thể xử lý lại; triển khai nhiều máy
  nên chuyển sang hàng đợi công việc riêng.
- Đăng ký tài khoản đang mở cho mọi người. Đăng nhập sai quá `LOGIN_MAX_FAILED_ATTEMPTS` lần
  (mặc định 10) trong `LOGIN_LOCKOUT_WINDOW_SECONDS` giây tạm khóa email đó; bộ đếm nằm trong
  từng tiến trình API.
- Văn bản đã lập chỉ mục trước khi có bảng `document_chunks` vẫn truy vấn được: nội dung đoạn
  được đọc từ metadata cũ trong Pinecone.
