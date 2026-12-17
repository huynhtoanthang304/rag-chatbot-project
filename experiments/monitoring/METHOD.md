# Giám sát RAG Chatbot

## Dùng dashboard

Sau khi cài các gói trong requirements.txt, chạy từ thư mục gốc.

```powershell
python -m uvicorn api.main:app --host 127.0.0.1 --port 8017
```

Truy cập [chat](http://127.0.0.1:8017/) và [giám sát](http://127.0.0.1:8017/monitor). Bản mặc định dùng BM25 và trích dẫn trực tiếp. Chọn bộ dữ liệu **Benchmark** để xem lại hai lần chạy có Qwen3 1.7B và xác minh ngữ nghĩa. Bộ dữ liệu này chỉ đọc và tách khỏi các lượt chat thực tế.

1. Chọn phạm vi 50, 200 hoặc 1.000 yêu cầu mới nhất. Các chỉ số và ngưỡng P95 tính trên phạm vi này. Biểu đồ vẽ tối đa 75 lượt gần nhất. Cột cam có độ trễ bằng hoặc vượt P95.
2. Lọc **Chạm P95**, tìm mã lượt hỏi hoặc ID nguồn, chọn mã để xem chi tiết. Thời gian bước chỉ tính khi bước đó chạy. Các bước của Ollama gồm nạp model, xử lý prompt và sinh token, nằm trong thời gian gọi xác minh hoặc sinh. Không cộng lại hai lần.
3. Trong chat, chọn **Hữu ích** hoặc **Chưa đúng**. Mỗi lượt có một phiếu, được phép đổi. Các lượt trả lời từ cache vẫn có mã riêng. Chọn **Chờ duyệt** để xem phản hồi tiêu cực, lỗi và trường hợp dùng kết quả dự phòng. Lưu kết luận Đạt, Cần sửa hoặc Chờ duyệt cùng ghi chú. Xác nhận phản hồi đã xử lý sẽ loại nó khỏi hàng chờ. Đổi phiếu không xóa đánh giá trước đó.
4. Mặc định chỉ lưu thông số kỹ thuật. Khi chưa có nội dung hội thoại, người duyệt chỉ phân tích được nguồn, điểm và lỗi kỹ thuật. Chỉ bật lưu câu hỏi và câu trả lời khi có cơ sở lưu dữ liệu. Không nhập thông tin nhạy cảm vào ghi chú.

## Cấu hình và giới hạn

| Biến môi trường | Mặc định | Tác dụng |
|---|---|---|
| FINMATE_TRACE_DB | data/processed/monitor.sqlite3 | SQLite riêng của ứng dụng |
| FINMATE_TRACE_LIMIT | 5000 | Số lượt gần nhất giữ lại, gồm phiếu và ghi chú |
| FINMATE_MONITOR_KEY | trống | Không có khóa thì API quản trị chỉ nhận kết nối loopback trực tiếp. Đặt khóa riêng khi qua Docker hoặc proxy |
| FINMATE_CAPTURE_TEXT | 0 | Đặt 1 và cấu hình khóa quản trị để lưu nội dung hội thoại mới |

Nhập khóa trên dashboard khi được hỏi. Trình duyệt giữ khóa trong bộ nhớ trang. API nhận tiêu đề Authorization dạng Bearer. Với Docker Compose, cấu hình FINMATE_MONITOR_KEY trước khi khởi động, dùng cổng 8018. Dữ liệu nằm trong volume telemetry. Tắt lưu nội dung sẽ ẩn các trường này trên dashboard, nhưng dữ liệu cũ vẫn tồn tại trong SQLite đến khi bị thay thế theo giới hạn lưu. Không đưa tệp SQLite hoặc khóa lên Git. Đây là cấu hình demo cục bộ, chưa có tài khoản phân quyền và xác thực người đánh giá riêng.

| Endpoint | Công dụng |
|---|---|
| POST /api/chat | Trả thêm request_id để liên kết phản hồi |
| POST /api/feedback | Nhận request_id và vote bằng up hoặc down |
| GET /api/monitoring | Tham số source là live, old hoặc new. Giới hạn limit từ 1 đến 1.000 |
| POST /api/monitoring/review | Nhận request_id, verdict bằng pass, fail hoặc pending và note tối đa 500 ký tự |

Độ trễ dashboard tính từ lúc vào runtime đến lúc có kết quả, gồm thời gian xếp hàng, không gồm ghi SQLite. Trường elapsed_ms trả qua API tính cả ghi log. Yêu cầu đồng thời dùng chung kết quả ghi thời gian chờ riêng, không nhân số token. Bộ đếm token dùng số liệu phản hồi của Ollama. Nếu dịch vụ không phản hồi, không có token để cộng. Lỗi ghi SQLite được ghi cảnh báo và không làm mất câu trả lời. Bản ghi lỗi không chứa thông báo ngoại lệ gốc. Yêu cầu bị FastAPI từ chối trước khi gọi runtime không được tính.

## Đối chứng P95

Giữ 110 câu, thứ tự, BM25, bộ lọc ngữ nghĩa, chế độ evidence, Qwen3 1.7B và CPU như [phép đo trước](../inference/README.md). Kiểm tra digest của model trước khi đo. Nạp model và chạy làm nóng ngoài phép đo. Mỗi cấu hình chạy 11 nhóm, mỗi nhóm 10 câu. Luân phiên cấu hình chạy trước và đảo thứ tự nhóm so với lần đo cũ. Không dùng cache có sẵn. Bản trước tối ưu tắt các tối ưu của giai đoạn 1, bản sau bật chúng. Cả hai đều lưu trace với cùng cấu hình. Dùng SQLite tạm để không trộn dữ liệu thử với phản hồi thật.

P95 là giá trị thứ 105 khi xếp 110 độ trễ tăng dần. Phân tích 6 câu chậm nhất, đối chiếu theo ID với lần trước. Trường ms tính đến khi runtime trả lời. wall_ms tính đến khi trả khỏi lớp giám sát, gồm lưu SQLite và chi phí điều phối. Phép đo không bao gồm mạng từ trình duyệt. Báo cáo tính tỷ trọng thời gian từ tổng thời gian của nhóm 6 câu. Thử thay riêng độ trễ 31 câu trả trực tiếp bằng giá trị sau tối ưu, giữ các câu khác ở giá trị trước, để đo tác động riêng tới thứ hạng P95. Đây là phép tính lại từ số đã đo. Không suy ra nguyên nhân biến động phần cứng từ hai lần chạy.

Để chạy lại, dùng Python 3.12 đã cài requirements-ai.txt và requirements-benchmark.txt, thư mục trọng số .models/reranker và máy chủ Ollama riêng với qwen3:1.7b. Cổng ví dụ có thể đổi. Chạy benchmark ghi đè tệp cùng tên, nên sao lưu dữ liệu cần giữ.

```powershell
$env:FINMATE_OLLAMA_PORT = "11437"
python -m evaluation.trace_benchmark
python -m evaluation.trace_report
python -m pytest -q
```

Lệnh thứ hai có thể chạy độc lập từ các tệp lưu sẵn. Để thử giao diện trên máy có Edge và Playwright cho Node.js, chạy `python -m tests.monitor_server` và `node tests/monitor_ui.cjs` ở hai cửa sổ. Biến MONITOR_SHOT cho phép chỉ định tệp ảnh chụp và kiểm tra thêm hai chế độ benchmark.
