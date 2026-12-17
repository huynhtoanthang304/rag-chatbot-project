# Đo ảnh hưởng của bộ lọc và bước hoàn thiện câu trả lời

## Ba cấu hình

1. **Mốc cũ** giữ nguyên các tệp trong [heldout](../heldout/README.md). Kiểm tra SHA-256 của dữ liệu, thứ tự câu hỏi, nhãn, ngữ cảnh và digest của từng mô hình trước khi so sánh.
2. **Bản rút gọn** chạy lại ba mô hình. Với kho BM25 đầy đủ, lọc theo nhóm dịch vụ ngoài phạm vi, điểm tối thiểu 8 và từ không có trong chỉ mục. Khi có ít nhất hai từ lạ, yêu cầu điểm từ 14. Các truy vấn ngắn khớp trực tiếp tiêu đề có ngoại lệ. Sau khi LLM chọn ID câu, tính thêm điểm cho cụm từ đặc trưng và các số liệu phù hợp với câu hỏi định lượng. Giữ thêm điều kiện liền kề và bảo toàn thứ tự câu gốc.
3. **Bản hiện tại** bổ sung quy tắc về dịch vụ chưa hỗ trợ và phân biệt một số yêu cầu xem dữ liệu cá nhân với câu hỏi hướng dẫn. Giữ đoạn văn ngắn chứa dẫn chứng hoặc nhiều cụm từ trùng với câu hỏi để giảm mất điều kiện. Các dòng bảng vẫn có thể đứng riêng. Các bước này được chạy lại trên chính ID câu đã giải mã trong lượt đo mới. Prompt, tham số mô hình và nguồn của mọi yêu cầu giữ lại không đổi. Mã đánh giá dừng nếu phát hiện đổi nguồn hoặc thiếu kết quả cần dùng.

Chỉ chế độ `FINMATE_ANSWER_MODE=evidence` dùng thuật toán chọn câu này. Khi không cấu hình LLM, ứng dụng vẫn trả đoạn nguồn. Bộ lọc chủ đề chạy trước khi gọi mô hình. Ngưỡng BM25 chỉ áp dụng với chế độ bm25 và kho all.

## Cách đọc kết quả

- Trên 50 câu cũ, tính đạt khi từ chối đúng hoặc chọn đúng mục và chứa mọi câu tham chiếu. Điểm này không phạt câu dư. Bộ 50 câu đã được xem khi sửa chính sách, nên dùng để kiểm tra hồi quy.
- Trên 40 câu có đáp án, F1 tính trung bình từng câu theo tập dẫn chứng. Nếu truy xuất sai, dùng thêm lượt cung cấp đúng nguồn để đánh giá riêng phần tạo câu trả lời. Chỉ số `live_f1` tính 0 cho câu truy xuất sai. Xem [quy tắc chấm ban đầu](../heldout/METHOD.md).
- Khoảng tin cậy lấy mẫu lại theo 20 mục tài liệu, 5.000 lần, giữ cặp câu cùng mục. Đây là thống kê mô tả trên tập nhỏ từng được phân tích lỗi. Không suy rộng mức tăng sang người dùng thực.
- Độ trễ P50, P95 và CPU chỉ tính lời gọi Ollama sau làm nóng cho cùng tập câu gửi đến mô hình ở cả hai phiên bản. RAM đỉnh là RSS của nhóm tiến trình trong toàn lượt đo, bao gồm câu bổ sung có nguồn đúng. Một lần chạy trên máy dùng chung, tải nền và tốc độ CPU có thể thay đổi. Không đo thời gian xuyên suốt từ giao diện.
- [24 câu bổ sung](../../data/scope-check.tsv) được viết sau khi chốt quy tắc. 12 câu hợp lệ dùng mục tài liệu đã có trong tập phát triển, 12 câu còn lại kiểm tra các chủ đề gần phạm vi. Kiểm tra không trùng câu sau chuẩn hóa. So sánh truy xuất hai phiên bản và chỉ chạy Qwen3 1.7B cho phiên bản hiện tại trên bộ bổ sung. Chưa có người đánh giá độc lập.

## Chạy lại

Chạy từ thư mục gốc bằng Python 3.12 với một máy chủ Ollama cục bộ dành riêng cho benchmark. Cần có ba model trong [model_benchmark.py](../../evaluation/model_benchmark.py). Script sẽ dỡ model giữa các lượt, ghi đè kết quả mới trong thư mục này và giữ nguyên kết quả trong heldout. Sao lưu kết quả cần giữ trước khi chạy.

```powershell
python -m pip install -r requirements-benchmark.txt
$env:FINMATE_OLLAMA_PORT = "11436"
python -m evaluation.heldout
python evaluate.py --expanded --output experiments/scope_v2/dev.json
python -m evaluation.model_benchmark qwen3:1.7b llama3.2:1b qwen3:4b
python -m evaluation.model_report
python -m evaluation.policy_report
python -m evaluation.scope_check --measure
python -m pytest -q
```

Để chấm lại dữ liệu đã lưu, dùng `python -m evaluation.policy_report` và `python -m evaluation.scope_check` (bỏ cờ đo). [summary.json](summary.json) và [scores.csv](scores.csv) thuộc bản rút gọn. [comparison.json](comparison.json) chứa đủ ba cấu hình. Trong tệp chi tiết, trường `correct_context_answer` là câu trả lời khi cung cấp đúng nguồn, kể cả khi truy xuất thực tế sai.
