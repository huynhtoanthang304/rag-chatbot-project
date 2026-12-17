# RAG Chatbot · Hỏi đáp tiếng Việt cho dịch vụ ví điện tử

[English](README.md) · [Video demo](docs/demo.webm)

RAG Chatbot trả lời câu hỏi dựa trên FAQ và tài liệu có phiên bản. Tất cả quy định, mức phí và hạn mức đều hư cấu. Ứng dụng chỉ tra cứu tài liệu công khai của ví giả lập.

## Giám sát và phản hồi

Chọn **Giám sát** trên giao diện hoặc mở `/monitor` để xem P50, P95, thời gian từng bước, token, cache, lỗi và phản hồi. Chọn **Benchmark · Sau tối ưu** để xem dữ liệu đã đo mà không cần chạy Ollama. [Báo cáo P95](experiments/monitoring/README.md) và [hướng dẫn vận hành](experiments/monitoring/METHOD.md) mô tả phép đối chứng, cách bật ghi nội dung và giới hạn truy cập.

## Tối ưu suy luận

API bật cache trong RAM và gộp yêu cầu đồng thời theo từng worker. Chế độ `evidence` còn bỏ qua bước sinh nếu mọi lựa chọn dẫn chứng hợp lệ đều cho cùng kết quả. Xem [so sánh trên 110 câu, tải đồng thời và cách chạy lại](experiments/inference/README.md). Kiểm tra cấu hình tại `/health`. Đặt `FINMATE_OPTIMIZE=0` trước khi chạy API để đối chứng.

## Kiểm tra khả năng trả lời và LLM-as-a-Judge

Xem [thí nghiệm kiểm tra ngữ nghĩa và chấm câu trả lời](experiments/semantic/README.md). Để bật xác minh trước khi sinh, cài `requirements-ai.txt`, chuẩn bị cross-encoder tại `.models/reranker` và chạy Ollama với Qwen3 1.7B. Đặt thêm hai biến sau trước khi khởi động API.

```powershell
$env:FINMATE_SEMANTIC = "1"
$env:FINMATE_VERIFIER = "qwen3:1.7b"
```

Kiểm tra `semantic` và `verifier` tại `/health`. Mặc định tính năng này tắt để cấu hình BM25 tối giản vẫn hoạt động. Judge chạy riêng khi đánh giá, không tăng số lần gọi mô hình của mỗi lượt chat.

## Phát hiện câu hỏi ngoài phạm vi và chọn dẫn chứng

Xem [so sánh trước và sau](experiments/scope_v2/README.md) và [24 câu kiểm tra bổ sung](data/scope-check.tsv). Bộ lọc kết hợp chủ đề, điểm BM25 và từ vựng trong kho tài liệu. Chế độ evidence chọn câu nguyên văn rồi giữ thêm ngữ cảnh liên quan. Các thử nghiệm mới nằm trong `experiments/scope_v2`. Số liệu trong `experiments/heldout` là mốc ban đầu.

## Đánh giá 200 câu và so sánh ba mô hình

Bộ hiện tại có **150 câu phát triển và 50 câu test**. Tập test tách riêng theo ID mục tài liệu, có nhãn đến từng câu dẫn chứng. Xem [kết quả ba mô hình](experiments/heldout/README.md), [phương pháp và cách chạy lại](experiments/heldout/METHOD.md), [dữ liệu test](data/test.tsv) và [điểm từng câu](experiments/heldout/scores.csv). Dùng `python evaluate.py --expanded` để đánh giá truy xuất trên 150 câu. Các lệnh cũ không có cờ này giữ tập 86 câu để tái lập mốc trước.

## Thử nghiệm ban đầu trên 10 câu tiếng Việt

Xem [thực nghiệm Llama và Qwen](experiments/comparison/README.md). Để dùng cấu hình của demo, đặt các biến bên dưới trước khi chạy Uvicorn. Ollama cần có qwen3:1.7b. Đổi 11436 thành 11434 nếu dùng cổng Ollama mặc định.

```powershell
$env:FINMATE_MODEL = "qwen3:1.7b"
$env:FINMATE_OLLAMA_PORT = "11436"
$env:FINMATE_ANSWER_MODE = "evidence"
```

Chế độ evidence chọn câu từ nguồn và bảo toàn điều kiện. Chế độ generate sinh văn bản tự do với bộ lọc nghiêm ngặt. Khi bỏ biến FINMATE_MODEL, hệ thống trích trực tiếp tài liệu. Các kết quả experiments/ollama.json là mốc thử nghiệm trước khi nâng cấp.

## Chạy thử với Python 3.12 và PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m ingestion.pipeline
python -m pytest -q
python -m uvicorn api.main:app --host 127.0.0.1 --port 8017
```

Mở [RAG Chatbot](http://127.0.0.1:8017/) hoặc [tài liệu API](http://127.0.0.1:8017/docs). Máy đã có đủ thư viện có thể chạy ngay lệnh cuối trong thư mục dự án. Mặc định BM25 tìm các đoạn tài liệu và ứng dụng trích nguyên văn, không cần tải mô hình.

| Câu hỏi | Cách kiểm tra |
|---|---|
| Mã QR động theo đơn có hiệu lực bao lâu? | Mở nguồn KB-qr-v2 và tìm mốc 5 phút trong bảng |
| Phí chuyển tiền liên ngân hàng là bao nhiêu? | Sổ tay nêu mức 2.000 đồng từ lần thứ 6 |
| Còn hạn mức thì sao? | Sau câu hỏi về phí chuyển tiền, hệ thống bổ sung chủ đề từ nguồn vừa trích |
| Nếu thanh toán thất bại thì bao lâu được hoàn tiền? | Kiểm tra điều kiện và mốc 1 đến 3 ngày làm việc |

API nhận question và previous_source tùy chọn. Giao diện giữ tối đa 20 lượt trong sessionStorage của tab. Khi bấm Trò chuyện mới, lịch sử hiển thị và ngữ cảnh trong tab được xóa. Backend chỉ dùng nguồn gần nhất để diễn giải một số câu hỏi ngắn về hạn mức hoặc phí. Endpoint POST /api/chat/stream gửi sự kiện SSE theo bước thực thi, sau đó gửi văn bản đã kiểm tra và kết quả cuối.

## Từ JSON tới câu trả lời

Bản xuất [finmate_export.json](data/raw/finmate_export.json) dùng bố cục exportDate, database và tables của một bản xuất cơ sở dữ liệu theo bảng. Mã nguồn và nội dung tài chính được viết riêng. Dữ liệu công ty kiến trúc không đi kèm ứng dụng.

1. [pipeline.py](ingestion/pipeline.py) kiểm tra ID, ngày, trạng thái và liên kết giữa bài viết với dịch vụ. Chạy lại sau khi sửa JSON để tái tạo từng bảng trong data/processed, chunks.jsonl và audit.json. Khởi động lại API để đọc JSON mới. API dùng chung hàm xử lý, không cần bản sao đã tách.
2. [versions.py](ingestion/preprocessing/versions.py) lọc theo trạng thái và ngày hiệu lực, bỏ nội dung rỗng và bản nhập trùng. Trong 20 bản ghi HTML có 10 bài được giữ, 6 bản hết hạn, 1 bản nháp, 1 bản chưa hiệu lực, 1 bản trùng và 1 bản rỗng. Mỗi mục có tiêu đề và mã ổn định. Bảng được chuyển thành các dòng giữ tên cột và giá trị. 43 mục dài cộng 36 FAQ tạo 79 đoạn tra cứu.
3. [hybrid_retriever.py](retrieval/hybrid_retriever.py) chuẩn hóa tiếng Việt, dùng từ đơn và cặp từ cho BM25. Chế độ hybrid chạy E5 và BM25 độc lập trước khi hợp nhất hai danh sách bằng RRF. Chế độ rerank chấm lại các ứng viên bằng thứ hạng từ khóa, thứ hạng ngữ nghĩa và phần giao với tiêu đề. Chế độ cross dùng Cross-Encoder đa ngôn ngữ mmarco-mMiniLMv2-L12-H384-v1 chấm từng cặp câu hỏi và đoạn văn trong top 5 của RRF.
4. [workflow.py](core/workflow.py) dùng LangGraph để bổ sung chủ đề cho câu hỏi tiếp nối, tìm đoạn phù hợp và gọi mô hình sinh hoặc trả trích dẫn. Khi không đủ căn cứ, bot từ chối trả lời.

## Tìm từng phần trong mã nguồn

| Thành phần AI Engineering | Điểm vào | Chế độ sử dụng |
|---|---|---|
| Chuẩn hóa và chia đoạn HTML | [parse_html, table_lines](ingestion/preprocessing/html.py) và [long_chunks](ingestion/chunking/sections.py) | Mọi chế độ |
| Chia FAQ, tạo metadata | [faq_chunks, chunks](ingestion/chunking/sections.py) | Mọi chế độ |
| Tokenization và BM25 | [normalize, terms](retrieval/sparse_retriever.py) và [BM25](scoring/bm25.py) | Mọi chế độ |
| Embedding và Qdrant | [E5.encode](embedding/embedder.py) và [Dense.rank](retrieval/dense_retriever.py) | hybrid, rerank, cross |
| Reciprocal Rank Fusion | [fuse](scoring/rrf.py) | hybrid, rerank, cross |
| Xếp hạng có trọng số hoặc Cross-Encoder | [weighted](reranking/reranker.py) và [CrossReranker](reranking/cross_encoder.py) | rerank hoặc cross |
| Bổ sung ngữ cảnh, gọi LLM và kiểm tra điều kiện | [build_graph](core/workflow.py), [generate](llm/generator.py), [preserves_conditions](evaluation/hallucination.py) | Dùng FINMATE_MODEL để bật sinh câu trả lời |
| Đánh giá truy xuất và ghi lỗi | [benchmark](evaluation/retrieval_eval.py) | Chạy độc lập với API |

Với chế độ cross, hai danh sách top 10 được hợp nhất bằng RRF. Cross-Encoder chỉ sắp lại 5 ứng viên đầu. Mỗi câu hỏi hiện đưa tối đa hai đoạn vào mô hình sinh. Qdrant được tạo lại trong bộ nhớ mỗi lần khởi động, chưa có cập nhật chỉ mục tăng dần.

## Bật các thành phần tùy chọn

Để thử tìm kiếm ngữ nghĩa trên CPU, cài thư viện và tải trọng số một lần. Qdrant chạy trong bộ nhớ. Bỏ --cross nếu chỉ cần E5. Khi đã có đủ trọng số trong .models thì bỏ qua bước tải.

```powershell
python -m pip install -r requirements-ai.txt
python download_model.py --cross
$env:FINMATE_SEARCH = "hybrid"
python -m uvicorn api.main:app --host 127.0.0.1 --port 8017
```

Đặt FINMATE_SEARCH thành bm25, hybrid, rerank hoặc cross trước khi chạy. Muốn thử sinh câu trả lời, mở dịch vụ Ollama trên máy với mô hình đã cài rồi thiết lập các biến sau trước khi khởi động API.

```powershell
$env:FINMATE_MODEL = "llama3.2:1b"
$env:FINMATE_OLLAMA_PORT = "11434"
```

Chỉ câu hỏi sổ tay và đoạn tìm được gửi đến Ollama trên localhost. Trường engine cho biết cách trả lời thực tế. Khi dịch vụ lỗi, sai số liệu hoặc độ trùng từ quá thấp, hệ thống dùng văn bản nguồn. Bộ lọc không bảo đảm phát hiện mọi sai lệch về nghĩa. Giao diện demo một người dùng chưa có xác thực, chỉ nên dùng trên localhost với dữ liệu mẫu.

## Thực nghiệm truy xuất

```powershell
python -X utf8 evaluate.py --corpus faq --output benchmark-faq.json
python -X utf8 evaluate.py --corpus long --output benchmark-long.json
python -X utf8 evaluate.py --output benchmark-bm25.json
python -X utf8 evaluate.py --mode cross --output benchmark-hybrid.json
```

Bộ phát triển [FAQ](data/eval.tsv) và [tài liệu dài](data/eval-long.tsv) có 74 câu gắn một ID đích và 12 câu ngoài phạm vi. Kết quả trên toàn bộ 79 đoạn trước bước từ chối được ghi trong [báo cáo](benchmark-hybrid.json).

| Phương pháp | Recall@1 | Recall@5 | MRR@10 |
|---|---:|---:|---:|
| BM25 | 0,9054 | 1,0000 | 0,9482 |
| E5 đa ngôn ngữ | 0,6757 | 0,7703 | 0,7223 |
| RRF | 0,7703 | 0,9865 | 0,8552 |
| Xếp hạng lại theo trọng số | 0,9054 | 1,0000 | 0,9437 |
| RRF + Cross-Encoder | 0,6351 | 0,9865 | 0,7775 |

BM25 có MRR@10 cao nhất trên bộ này nên được chọn mặc định. [Báo cáo BM25](benchmark-bm25.json) lưu câu truy vấn sai và kết quả sau bộ lọc. Tập nhỏ, tự biên soạn và đã dùng khi phát triển quy tắc. Một số FAQ và mục dài cùng trả lời được một câu nhưng chỉ một ID được tính đúng. Các số liệu đo truy xuất, chưa đo chất lượng hội thoại hay độ chính xác của mô hình sinh trên dữ liệu độc lập.

## Phân tích lỗi

Với câu hỏi không dấu về cách liên kết thẻ, BM25 chọn bài giới hạn số thẻ vì có nhiều từ khóa trùng. Với câu hỏi về hạn mức chuyển khoản trong ngày, truy xuất trả về mục chi tiết transfer#limits thay cho FAQ transfer-limit. Cả hai đoạn đều chứa hạn mức. Vì vậy cần rà soát nhãn nhiều đáp án trước khi kết luận về độ chính xác của câu trả lời.

Các báo cáo chỉ tính thời gian xếp hạng tài liệu, chưa bao gồm thời gian nạp mô hình hoặc sinh câu trả lời. Chạy lại lệnh đánh giá trên cùng thiết bị khi so sánh độ trễ.

## Chatbot nhiều nguồn và kiểm thử đầu cuối

Thử “Phí và hạn mức chuyển tiền?” để xem hai nguồn trong cùng câu trả lời. [Context builder](retrieval/context_builder.py) hỗ trợ hai ý tách bằng dấu hỏi hoặc dấu chấm phẩy, cùng mẫu hỏi phí và hạn mức. Giới hạn mặc định là hai đoạn nguyên vẹn trong 2.600 ký tự. Trường sources chứa danh sách, source là phần tử đầu để tương thích với ứng dụng cũ.

Trên máy phát triển hiện tại, Ollama dùng cổng 11436. Khi cài mới, cổng mặc định là 11434. Thay đổi biến môi trường trước khi chạy Python.

```powershell
python -m evaluation.generation_eval
$env:FINMATE_OLLAMA_PORT = "11436"
python -m evaluation.generation_eval --model llama3.2:1b --judge llama3.2:1b --output experiments/ollama.json
python -m venv .venv-eval
.\.venv-eval\Scripts\python.exe -m pip install -r requirements-eval.txt
.\.venv-eval\Scripts\python.exe evaluation/ragas_eval.py experiments/generation.json
```

[Kiểm thử trả lời](experiments/ollama.json) kiểm tra ID nguồn, dữ kiện và từ chối. Trong 7 câu thử có 2 câu ngoài phạm vi. Trong 5 câu có tài liệu, bộ lọc trả trích dẫn gốc 4 lần. Cùng mô hình sinh và chấm nên nhận định của judge chỉ dùng tham khảo. Sao chép báo cáo trước khi điền human_verdict và human_notes để tránh ghi đè khi chạy lại. [RAGAS](experiments/generation.ragas.json) đo độ phủ văn bản tham chiếu bằng NonLLMContextRecall với ngưỡng 0,99 trên 5 câu có tài liệu. Đây là kiểm tra nhỏ, chưa đánh giá được tính trung thực về nghĩa.

## Docker

```powershell
docker compose up --build -d --wait
docker compose down
```

Lệnh đầu khởi động [bản trích dẫn BM25](http://127.0.0.1:8018/) với health check. Lệnh sau dừng container. Bản Docker nhẹ không đóng gói trọng số hay Ollama. Dùng bản Python để thử E5, Cross-Encoder và Qwen. Giữ dữ liệu cá nhân ngoài kho demo. Dashboard Docker hiển thị sẵn benchmark chỉ đọc. Muốn duyệt phản hồi trực tiếp qua Docker, đặt FINMATE_MONITOR_KEY trước khi chạy Compose và nhập khóa trên dashboard.
