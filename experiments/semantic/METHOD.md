# Cách đánh giá

## Xác minh trước khi trả lời

Giữ nguyên dữ liệu ví FinMate giả lập, BM25 và bộ lọc từ [lần đo trước](../scope_v2/README.md). Với mỗi mục được chọn, cross-encoder cục bộ nhận câu hỏi và tiêu đề kèm nội dung mục. Điểm là giá trị thô của model, không phải xác suất.

Trong [150 câu phát triển](dev.json), cả 17 câu ngoài phạm vi có điểm dưới −3,6 trên kết quả BM25 đầu tiên. Một số câu hợp lệ cũng có điểm thấp, đặc biệt khi viết không dấu. Dùng −3,6 để chọn câu cần kiểm tra thêm. Ngưỡng này phụ thuộc model và kho tài liệu.

- Nếu có thuật ngữ viết hoa chưa xuất hiện trong chỉ mục hoặc đồng thời có từ lạ và điểm thấp, hệ thống từ chối. Bỏ qua một số từ hội thoại, số và đơn vị viết tắt.
- Nếu chỉ có một tín hiệu bất thường, yêu cầu Qwen3 1.7B trả ID câu hỗ trợ hoặc 0 khi không đủ nguồn. Khi không thể kết nối hoặc ID không hợp lệ, API báo chưa thể xác minh. Benchmark dừng nếu gặp lỗi dịch vụ.
- Với câu nhiều ý, từng phần phải qua kiểm tra. Câu bị từ chối không chuyển sang bước sinh. Trường `calls` đếm số yêu cầu cần sinh câu trả lời. `verifier_calls` đếm riêng lượt xác minh bằng LLM.

Chạy lại truy xuất và xác minh thực trên các bộ 50, 24, 20 và 16 câu. So sánh từng câu với bộ lọc cũ. Chỉ hai bộ đầu có nhãn tới từng câu dẫn chứng. Khi nguồn và câu hỏi giữ nguyên, chấm lại lựa chọn của mô hình từ lượt chạy trước. Kiểm tra đầu vào trước khi dùng lại, không đo lại độ trễ sinh hay RAM của ba mô hình. Thời gian truy xuất mới gồm cả xác minh khi có, loại thời gian khởi tạo cross-encoder.

Đã xem lỗi ở 50, 24 và 20 câu để cải thiện hệ thống. Bộ 16 câu được viết sau khi chốt quy tắc cuối. Tất cả đều tự soạn, cùng kho tài liệu, chưa được thẩm định độc lập. Nhãn + và - trên hai bộ mới chỉ thể hiện câu trong hoặc ngoài phạm vi. Câu hợp lệ đi qua bộ lọc chưa chắc truy xuất đúng nguồn.

## Chấm sau khi trả lời

Hai phiên bản đều dùng Qwen3 1.7B cục bộ, nhiệt độ 0, tắt suy luận dài, chấm xen kẽ trên cùng từng ví dụ. Mốc cũ dùng prompt tiếng Việt và các kiểm tra đã có. Bản mới yêu cầu nhãn A/B/C/D, mức đầy đủ và vị trí dẫn chứng. Kiểm tra số, đơn vị, mốc trước/sau, hạn mức theo kỳ và loại thông tin người dùng yêu cầu. Lưu riêng kết quả mô hình và kết quả sau kiểm tra.

Mỗi ca có hai nhãn chuẩn độc lập về nội dung, gồm có căn cứ và đúng trọng tâm. Một câu trả lời đúng loại thông tin nhưng sai số tiền vẫn có thể đúng trọng tâm. Một ca đạt khi cả hai nhãn đúng. Chấp nhận nhầm là cho cả hai nhãn đúng với câu trả lời có ít nhất một nhãn chuẩn âm. Chưa có nhãn riêng để đo độ chính xác của mức đầy đủ và vị trí dẫn chứng. Đề xuất dẫn chứng không bảo đảm mọi khẳng định đều có căn cứ.

## Chạy lại

Cài `requirements-ai.txt`, chuẩn bị trọng số trong `.models/reranker` và một máy chủ Ollama có `qwen3:1.7b`. Ví dụ dùng cổng 11437, thay bằng cổng máy chủ hiện có. Chạy ở thư mục gốc. Các lệnh ghi đè báo cáo cùng tên, nên lưu bản cần giữ trước.

```powershell
$env:FINMATE_OLLAMA_PORT = "11437"
python -X utf8 -m evaluation.semantic_dev
python -X utf8 -m evaluation.semantic_benchmark
python -X utf8 -m evaluation.judge_benchmark
python -X utf8 -m evaluation.judge_report
python -m pytest -q
```

Để chạy thử API với xác minh, đặt thêm `FINMATE_SEMANTIC=1`, `FINMATE_MODEL=qwen3:1.7b` và `FINMATE_ANSWER_MODE=evidence` trước khi khởi động. Chạy Judge bằng `python -m evaluation.generation_eval --model qwen3:1.7b --judge qwen3:4b` nếu đã tải cả hai model. Lệnh này kiểm tra riêng phần sinh và chấm trên bộ smoke test.
