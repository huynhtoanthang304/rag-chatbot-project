# Tối ưu suy luận với Qwen3 1.7B

**110 câu khác nhau, nhanh hơn 21,8% theo tổng thời gian xử lý.** Đã so sánh chính xác văn bản trả lời và danh sách ID nguồn theo thứ tự. Không có khác biệt trên 110 câu, không có lượt lỗi phải dùng phương án dự phòng. Không fine-tune hoặc thay trọng số.

## Kết quả khi chưa có câu trả lời trong cache

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Tổng thời gian | 377,22 s | 295,06 s |
| Số câu mỗi giây | 0,292 | 0,373 |
| P50 trên 110 câu | 3.273 ms | 152 ms |
| P50 trên 76 câu được trả lời | 4.232 ms | 3.854 ms |
| P95 trên 110 câu | 11,13 s | 11,78 s |
| Lượt gọi sinh | 76 | 45 |
| Lượt gọi xác minh | 13 | 13 |
| Token đầu vào do Ollama báo | 21.227 | 15.735 |
| Token đầu ra | 850 | 614 |
| CPU-giây | 1.600,67 | 1.240,22 |
| RAM đỉnh theo RSS | 3,19 GiB | 3,07 GiB |
| Đúng nguồn và đủ dẫn chứng hoặc từ chối đúng | 66/74 | 66/74 |
| Từ chối đúng câu ngoài phạm vi | 33/40 | 33/40 |
| Từ chối nhầm câu hợp lệ | 1/70 | 1/70 |

P50 toàn bộ giảm mạnh vì 34 câu bị từ chối và 31 câu được trả trực tiếp mà không cần gọi sinh. Trong 31 câu này, P50 giảm từ 2.833 xuống 84 ms. Với 45 câu vẫn cần sinh, P50 từ 4.925 xuống 4.844 ms. **P95 tăng khoảng 5,9%**. Những yêu cầu cần cả xác minh và sinh vẫn có thể chậm. Một lần chạy trên máy dùng chung chưa đủ để quy thay đổi P95 cho một nguyên nhân cụ thể.

## Cache và tải đồng thời

- **Yêu cầu trùng đồng thời.** Hai đợt, mỗi đợt có bốn yêu cầu với hai cặp trùng. Cache ban đầu trống. Số lần gọi sinh giảm từ 8 xuống 4, tổng thời gian từ 28,75 xuống 15,14 giây và thông lượng từ 0,278 lên 0,528 câu/giây. So sánh [trước](old-burst.json) và [sau](new-burst.json). Mẫu này chỉ phản ánh tải có yêu cầu trùng.
- **Hỏi lại ngay qua API.** [FastAPI TestClient](api_cache.json) gửi bốn câu khác nhau cần sinh rồi lặp lại mười vòng. 40/40 lượt sau trúng cache, P50 là 1,42 ms và P95 là 8,77 ms. Thời gian đo gồm kiểm tra đầu vào và tuần tự hóa JSON trong tiến trình, không gồm mạng bên ngoài.
- **Hỏi lại sau một vòng chạy dài.** [Chạy lại 110 câu](warm.json) chỉ có 4 lượt trúng cache vì TTL là 300 giây. Còn 106 lượt phải xử lý lại. Tổng thời gian 272,83 giây. Hiệu quả cache phụ thuộc tần suất lặp trong thời hạn lưu.

## Cách hoạt động

[Inference](../../core/inference.py) xử lý yêu cầu bất đồng bộ và chuyển pipeline đồng bộ sang luồng nền. Hai yêu cầu có cùng nội dung và ngữ cảnh đến đồng thời dùng chung một tác vụ. Việc hủy một yêu cầu không hủy kết quả người khác đang đợi. Giới hạn số pipeline được xử lý song song để tránh nhiều lượt suy luận cùng tranh CPU.

Cache truy xuất dùng câu hỏi sau viết lại. Cache trả lời phân biệt nguyên văn câu hỏi, nguồn của lượt trước và chế độ sinh. Giữ nguyên dấu, chữ hoa và số. Mỗi worker có hai cache LRU trong RAM với TTL cố định. Không lưu kết quả trả lời dự phòng hay lỗi xác minh vào cache tương ứng. Cache có thể chứa nội dung câu hỏi và tài liệu trong RAM. Chỉ dùng với kho công khai FinMate. Khi thay model hoặc chỉ mục, khởi động lại worker để tạo cache mới.

Sau khi qua kiểm tra ngữ nghĩa, [bước chọn dẫn chứng](../../llm/evidence.py) chỉ trả trực tiếp nếu quy tắc có sẵn luôn lấy cùng dòng bảng, cùng tập câu hoặc cả đoạn ngắn. Với nhiều nguồn, mọi đoạn đều phải thỏa điều kiện này. Những câu còn lại giữ nguyên prompt và ngữ cảnh để tránh cắt mất điều kiện. Bước này chỉ áp dụng cho chế độ evidence. Các kết quả trả trực tiếp có `engine=extractive` và `direct=true`.

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---:|---|
| FINMATE_OPTIMIZE | 1 | Đặt 0 để chạy đối chứng |
| FINMATE_CACHE_SIZE | 256 | Số mục tối đa mỗi cache, 0 để tắt lưu |
| FINMATE_CACHE_TTL | 300 | Thời hạn tính bằng giây, 0 để tắt lưu |
| FINMATE_CONCURRENCY | 2 | Số pipeline đồng thời mỗi worker khi tối ưu |

API trả trường `cache` với giá trị `hit`, `miss`, `joined` hoặc `disabled`. Xem cấu hình đã nạp tại `/health`.

## Phương pháp và tái lập

Chạy CPU với [Qwen3 1.7B](provider.json), BM25, cross-encoder và xác minh ngữ nghĩa bật cho cả hai phiên bản. Chạy thật cả hai pipeline sau khi làm nóng, 11 nhóm mỗi nhóm 10 câu, luân phiên thứ tự phiên bản chạy trước. Không tái sử dụng câu trả lời cũ trong phép đo đầu tiên. Các tệp old-00 đến old-10 và new-00 đến new-10 lưu từng lượt. Các nhãn đến từng câu dẫn chứng chỉ có cho 50 + 24 câu. Hai bộ 20 và 16 câu còn lại chỉ có nhãn trong và ngoài phạm vi. Tất cả là dữ liệu giả lập của [lần đánh giá trước](../semantic/README.md).

Đo từ khi gửi yêu cầu vào runtime đến khi nhận kết quả, chưa gồm HTTP của API trừ bài thử TestClient. P95 lấy theo thứ hạng làm tròn lên. CPU và đỉnh RSS gồm Python, Ollama và tiến trình con, lấy mẫu khoảng 100 ms. RSS có thể đếm trùng bộ nhớ chia sẻ. Số token lấy từ phản hồi Ollama, có thể phụ thuộc cache tiền tố phía máy chủ. Không dùng số liệu tải nhỏ này để ước lượng khả năng chịu tải sản xuất.

Từ thư mục dự án, dùng Python 3.12 đã cài requirements-ai.txt và requirements-benchmark.txt, trọng số cục bộ tại .models/reranker và máy chủ Ollama riêng có qwen3:1.7b. Thay cổng bên dưới nếu cần. Chạy lại ghi đè các tệp cùng tên.

```powershell
$env:FINMATE_OLLAMA_PORT = "11437"
python -m evaluation.inference_benchmark
python -m evaluation.inference_report
python -m evaluation.cache_benchmark
python -m pytest -q
```

[Tổng hợp số liệu](summary.json) · [Mã benchmark](../../evaluation/inference_benchmark.py) · [Kiểm thử](../../tests/test_inference.py)
