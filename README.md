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

1. `POST /api/v1/documents` lưu file lên S3, tạo bản ghi `uploaded` và chạy xử lý nền.
2. Mỗi trang được render thành PNG (PyMuPDF), lưu lên S3 và gửi cho mô hình vision để trích xuất
   cấu trúc pháp lý và metadata (số hiệu, cơ quan ban hành, ngày hiệu lực...).
3. Nội dung được chia đoạn, tạo embedding và đẩy lên Pinecone; văn bản chuyển sang `ready`,
   hoặc `failed` kèm thông báo lỗi và có thể **xử lý lại**.
4. Khi truy vấn, hệ thống lọc văn bản theo phạm vi (hồ sơ, trạng thái và mốc hiệu lực), tìm kiếm
   ngữ nghĩa, ưu tiên khớp số hiệu/Điều/Khoản/Điểm, rồi gửi bằng chứng cùng ảnh trang gốc cho mô
   hình để tạo câu trả lời có căn cứ.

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

| Biến                                                              | Ý nghĩa                                                                                  |
| ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `SECRET_KEY`                                                      | Khóa ký JWT, tối thiểu 16 ký tự                                                          |
| `CORS_ORIGINS`                                                    | Origin được phép, phân cách bằng dấu phẩy (không cần khi đi qua proxy Next.js)           |
| `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, `POSTGRES_DATABASE`   | Kết nối PostgreSQL                                                                       |
| `DB_SSL_MODE`, `DB_SSL_ROOT_CERT`                                 | `disable`/`prefer`/`require`/`verify-ca`/`verify-full`; file CA tùy chọn để xác thực     |
| `OPENAI_API_KEY`, `OPENAI_VISION_MODEL`, `OPENAI_EMBEDDING_MODEL` | Mô hình trích xuất/trả lời và embedding                                                  |
| `PINECONE_API_KEY`, `PINECONE_INDEX_HOST`                         | Index Pinecone                                                                           |
| `AWS_REGION`, `S3_BUCKET_NAME`, `S3_ENDPOINT_URL`                 | Lưu trữ file; để trống `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` khi dùng IAM role     |
| `S3_PUBLIC_ENDPOINT_URL`                                          | Endpoint dùng để ký URL tải về cho trình duyệt, nếu khác `S3_ENDPOINT_URL`               |
| `S3_SERVER_SIDE_ENCRYPTION`                                       | Mặc định `AES256`; để trống nếu dịch vụ S3 không hỗ trợ                                  |
| `MAX_UPLOAD_SIZE_MB`, `VAG_*`                                     | Giới hạn upload, DPI render, số nguồn, kích thước đoạn, batch embedding                  |

Danh sách đầy đủ nằm trong `vag-law-platform-be/.env.example` và `app/core/config.py`.

## Chạy frontend

```bash
cd vag-law-platform-fe
npm ci
echo "BACKEND_INTERNAL_URL=http://localhost:8000" > .env.local
npm run dev                   # http://localhost:3000
```

Trình duyệt chỉ gọi `/api/v1/*` trên chính Next.js; route proxy chuyển tiếp sang
`BACKEND_INTERNAL_URL`, nên backend không cần mở ra internet.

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
`BACKEND_INTERNAL_URL` lúc chạy.

## API chính

| Phương thức | Đường dẫn                                         | Mô tả                                                     |
| ----------- | ------------------------------------------------- | --------------------------------------------------------- |
| `POST`      | `/api/v1/auth/register`, `/api/v1/auth/login`     | Đăng ký; đăng nhập bằng OAuth2 password form, trả về JWT  |
| `GET`       | `/api/v1/auth/me`                                 | Người dùng hiện tại                                       |
| `POST`      | `/api/v1/documents`                               | Tải PDF/PNG/JPEG/WebP kèm metadata pháp lý                |
| `GET`       | `/api/v1/documents`, `/api/v1/documents/{id}`     | Danh sách, chi tiết                                       |
| `PATCH`     | `/api/v1/documents/{id}`                          | Sửa metadata; chỉ lập chỉ mục lại khi trường được index đổi |
| `POST`      | `/api/v1/documents/{id}/reprocess`                | Xử lý lại văn bản bị lỗi                                  |
| `GET`       | `/api/v1/documents/{id}/download`                 | URL tải file gốc (presigned)                              |
| `DELETE`    | `/api/v1/documents/{id}`                          | Xóa file S3, vector Pinecone và bản ghi                   |
| `POST`      | `/api/v1/queries`                                 | Hỏi đáp có căn cứ                                         |
| `GET`       | `/api/v1/queries/history`                         | Lịch sử truy vấn                                          |
| `GET`       | `/api/v1/activities`, `/api/v1/activities/stats`  | Nhật ký hoạt động, số liệu tổng quan                      |

Mỗi người dùng chỉ thấy văn bản, vector (namespace Pinecone `user-<id>`) và lịch sử của mình.

## Giới hạn hiện tại

- Xử lý văn bản chạy bằng background task trong tiến trình API. Nếu tiến trình khởi động lại
  giữa chừng, văn bản có thể kẹt ở `uploaded`/`processing`; triển khai lớn nên chuyển sang hàng
  đợi công việc riêng.
- Đăng ký tài khoản đang mở cho mọi người và chưa giới hạn số lần đăng nhập sai.
