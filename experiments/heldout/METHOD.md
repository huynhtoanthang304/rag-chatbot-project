# Đánh giá RAG Chatbot trên tập test tách theo mục tài liệu

## Chọn dữ liệu trước khi chạy

Bộ 200 câu hỏi tiếng Việt được viết cho kho ví điện tử giả lập FinMate. Tập phát triển có 150 câu, gồm 86 câu cũ và 64 câu bổ sung. Trong đó 133 câu có nguồn và 17 câu ngoài phạm vi. Tập test có 40 câu gắn nguồn và 10 câu ngoài phạm vi. Không dùng kết quả test để thay đổi prompt, tham số, chọn nhãn hay sửa bộ tìm kiếm trong lần so sánh này.

- [Tập phát triển FAQ](../../data/eval.tsv), [tài liệu dài](../../data/eval-long.tsv), [câu bổ sung](../../data/dev-extra.tsv). Hai cột là ID nguồn và câu hỏi.
- [Tập test](../../data/test.tsv). Ba cột là ID nguồn, vị trí câu cần thiết tính từ 1 trong đoạn nguồn và câu hỏi. Dấu gạch ngang chỉ câu không có đáp án. Mỗi mục test có 2 câu hỏi.
- [Ảnh chụp dữ liệu và SHA-256](split.json) lưu nội dung câu tham chiếu, kết quả tìm kiếm và độ tương đồng cao nhất với tập phát triển tính bằng SequenceMatcher trên câu chuẩn hóa. Kiểm tra loại trùng chính xác sau khi bỏ dấu, chuyển chữ thường, bỏ dấu câu và chuẩn hóa khoảng trắng.
- Tập test không dùng lại ID mục đáp án trong các tập phát triển, 10 ca thử sinh và 12 ca thử judge trước đây. Việc tách diễn ra theo mục trong tài liệu, nên vẫn có thể chung bài cha, chủ đề hoặc kiến thức. Tài liệu vẫn nằm trong chỉ mục vì đây là tìm kiếm trên kho cố định. Đây là câu hỏi tự soạn, chưa có kiểm định độc lập của con người hoặc dữ liệu người dùng thật.

## Cách chấm

Dùng cấu hình chọn dẫn chứng của ứng dụng, BM25, nhiệt độ 0, think=false, tối đa 64 token đầu ra và định dạng JSON chứa ID câu. Mọi mô hình nhận cùng nội dung cho mỗi phép so sánh. Không dùng một trong ba mô hình để tự chấm hoặc chấm đối thủ. Các chỉ số này không đánh giá văn phong sinh tự do hay năng lực làm giám khảo của mô hình.

1. Chấm khả năng truy xuất trên 50 câu. Dùng lại kết quả BM25 cố định trong split.json. Các câu bot từ chối không gọi LLM.
2. Chấm khả năng chọn dẫn chứng khi có đúng nguồn trên 40 câu. Khi tìm đúng nguồn, tái sử dụng kết quả vừa chạy. Khi sai, chạy thêm với đoạn tham chiếu thay cho đoạn truy xuất. Những lượt bổ sung này có nhãn oracle, không cộng vào độ trễ và điểm toàn hệ thống.
3. Với mỗi câu, so tập câu được chọn và tập câu tham chiếu. Precision là phần câu chọn đúng trong các câu được chọn. Recall là phần câu tham chiếu đã lấy được. F1 bằng hai lần số câu chung chia cho tổng kích thước hai tập. Chọn rỗng được 0. Lấy trung bình không trọng số trên 40 câu. Trường full yêu cầu đủ mọi câu đích, exact còn yêu cầu không có câu thừa. Đo cả trước và sau bước ứng dụng tự bổ sung điều kiện hoặc trả toàn đoạn.
4. Trên 50 câu, chỉ tính đạt nếu đúng ID mục và đủ dẫn chứng sau xử lý, hoặc từ chối đúng câu ngoài phạm vi. Một mục tương đương khác vẫn bị tính sai. Xem raw và final để phân tích từng lỗi.
5. Ước lượng chênh lệch F1 bằng bootstrap ghép cặp, lấy mẫu lại 20 mục tài liệu với hoàn lại 5.000 lần, seed 42. Giữ cả hai câu mỗi mục cùng nhau. Khoảng phân vị 95% chỉ mô tả bất định lấy mẫu trong bộ nhỏ này.

## Đo tài nguyên

Ollama cục bộ, một yêu cầu tại một thời điểm, thứ tự Llama 3.2 1B, Qwen3 1.7B và Qwen3 4B. Dỡ mô hình trước khi chuyển, đo thời gian nạp riêng rồi làm nóng bằng một câu ngoài tập test. Mỗi mô hình chạy một lượt. Môi trường máy cá nhân vẫn có tiến trình nền, giới hạn nhiệt và bộ nhớ đệm có thể ảnh hưởng kết quả.

- P50 là trung vị và P95 dùng thứ hạng làm tròn lên của thời gian gọi HTTP Ollama trên các lượt live. Loại thời gian nạp, làm nóng, truy xuất, xử lý giao diện, câu từ chối trước LLM và lượt oracle. Tốc độ giải mã tính tổng token sinh chia tổng thời gian giải mã. Token của các họ mô hình có thể khác nhau.
- RAM là đỉnh tổng working set (RSS) của dịch vụ Ollama và tiến trình con trên Windows, lấy mẫu khoảng 100 ms và ở đầu/cuối yêu cầu sau khi làm nóng, gồm cả oracle. Không phải RAM riêng tuyệt đối của trọng số, có thể cộng lặp trang chia sẻ hoặc bỏ lỡ đỉnh ngắn. VRAM và mức lượng tử hóa lấy từ /api/ps. GiB tính theo 2^30 byte.
- CPU là tổng thời gian user + system của nhóm tiến trình trong yêu cầu live. CPU-giây/lượt phản ánh chi phí tính toán, số lõi trung bình bằng CPU-giây chia thời gian thực. Không đo điện năng.

## Tái lập

Các lệnh bên dưới mô tả phiên bản ban đầu. Mã hiện tại ghi dữ liệu vào thư mục mới. Xem [quy trình so sánh hiện tại](../scope_v2/README.md) để tránh ghi đè mốc cũ.

Chạy bằng Python 3.12 từ thư mục gốc với một Ollama riêng đã có ba mô hình, không có người dùng khác. Script dỡ các model thuộc phép thử trên cổng đã chỉ định. Sao lưu kết quả hiện có trước khi chạy lại vì tệp cùng tên sẽ được ghi đè.

```powershell
python -m pip install -r requirements-benchmark.txt
$env:FINMATE_OLLAMA_PORT = "11436"
python -m evaluation.heldout
python evaluate.py --expanded --output experiments/scope_v2/dev.json
python -m evaluation.model_benchmark
python -m evaluation.model_report
python -m pytest -q
```

Để chạy lại một model bị gián đoạn, thêm tên model sau evaluation.model_benchmark. Kiểm tra digest, quantization_level và context_length trong báo cáo thô trước khi đối chiếu các máy.
