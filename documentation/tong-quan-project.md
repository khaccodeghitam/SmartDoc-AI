# Tổng Quan Project SmartDoc AI

> Tài liệu này mô tả toàn bộ nội dung của project SmartDoc AI bằng ngôn ngữ bình thường, không có code. Mục đích là để bất kỳ ai cũng có thể hiểu project này làm gì, có gì, và được tổ chức như thế nào.

---

## 1. Project Này Là Gì?

**SmartDoc AI** là một ứng dụng web cho phép người dùng tải tài liệu lên (PDF, Word, PowerPoint, TXT, Markdown) và sau đó đặt câu hỏi bằng tiếng Việt hoặc tiếng Anh để nhận câu trả lời thông minh dựa trên nội dung các tài liệu đó. Nói đơn giản: thay vì phải đọc hàng trăm trang tài liệu, bạn chỉ cần hỏi và AI sẽ tìm và trả lời từ tài liệu đó.

Ứng dụng chạy hoàn toàn offline (trên máy tính cá nhân), không cần internet để trả lời, nhờ sử dụng mô hình AI chạy cục bộ thông qua phần mềm Ollama.

---

## 2. Công Nghệ Được Sử Dụng

- **Ngôn ngữ lập trình:** Python
- **Giao diện người dùng:** Streamlit (framework web Python)
- **Mô hình AI trả lời:** Ollama với model Qwen2.5 (1.5b, 3b hoặc 7b tham số)
- **Model nhúng văn bản (Embedding):** sentence-transformers paraphrase-multilingual-MiniLM-L12-v2 (hỗ trợ tiếng Việt và đa ngôn ngữ)
- **Cơ sở dữ liệu vector:** FAISS (Facebook AI Similarity Search) – lưu trữ và tìm kiếm theo ngữ nghĩa
- **Tìm kiếm từ khóa:** BM25 – tìm kiếm truyền thống dựa trên từ khóa
- **Đọc PDF:** PyMuPDF (pymupdf) và pdfplumber
- **Đọc Word:** python-docx
- **Đọc PowerPoint:** python-pptx
- **OCR (đọc chữ từ ảnh):** Tesseract OCR + pytesseract + Pillow
- **Xếp hạng kết quả:** cross-encoder ms-marco-MiniLM-L-6-v2

---

## 3. Cấu Trúc Thư Mục

```
project/
├── app.py                        ← Điểm khởi động ứng dụng
├── requirements.txt              ← Danh sách thư viện cần cài
├── .env.example                  ← Mẫu file cấu hình môi trường
├── .gitignore                    ← File bỏ qua khi dùng Git
├── corag_errors.log              ← File ghi log lỗi Co-RAG
├── check_tesseract.ps1           ← Script kiểm tra cài đặt Tesseract
├── tesseract-setup.exe           ← File cài đặt Tesseract OCR
│
├── src/                          ← Toàn bộ mã nguồn chính
│   ├── config.py                 ← Cấu hình toàn cục
│   ├── models.py                 ← Định nghĩa cấu trúc dữ liệu
│   ├── utils.py                  ← Các hàm tiện ích dùng chung
│   │
│   ├── presentation/             ← Tầng giao diện (UI)
│   │   ├── streamlit_app.py      ← Toàn bộ giao diện người dùng
│   │   └── ui_config.py          ← Cấu hình giao diện (màu sắc, CSS)
│   │
│   ├── application/              ← Tầng xử lý nghiệp vụ
│   │   ├── document_processing_pipeline.py  ← Xử lý và chia nhỏ tài liệu
│   │   ├── corag_chain_manager.py           ← Trả lời đa vòng (CoRAG)
│   │   ├── rag_chain_manager.py             ← Trả lời một vòng (RAG cơ bản)
│   │   ├── prompt_engineering.py            ← Xây dựng câu lệnh cho AI
│   │   └── query_rewriter.py                ← Viết lại câu hỏi thông minh
│   │
│   ├── data_layer/               ← Tầng dữ liệu
│   │   ├── pdf_document_storage.py          ← Đọc và lưu tài liệu
│   │   ├── faiss_vector_store.py            ← Tìm kiếm ngữ nghĩa (FAISS)
│   │   ├── multilingual_mpnet_embeddings.py ← Model nhúng văn bản
│   │   └── conversation_store.py            ← Lưu lịch sử trò chuyện
│   │
│   └── model_layer/              ← Tầng mô hình AI
│       └── ollama_inference_engine.py       ← Gọi AI và xử lý lỗi
│
├── data/                         ← Dữ liệu runtime (không commit lên Git)
│   ├── raw/                      ← Tài liệu người dùng đã tải lên
│   ├── index/                    ← FAISS index đã xây dựng
│   └── chat_history/             ← Lịch sử trò chuyện đã lưu
│
├── tests/                        ← Bộ kiểm thử tự động
│   └── test_rag_deterministic.py ← Test logic xử lý câu hỏi
│
├── scripts/                      ← Các script tiện ích
│   ├── inspect_index.py          ← Kiểm tra FAISS index
│   ├── test_multicolumn_pdf.py   ← Test đọc PDF 2 cột
│   └── test_pymupdf_blocks.py    ← Test đọc khối văn bản PDF
│
├── documentation/                ← Tài liệu dự án (tiếng Việt)
│   └── (21 file markdown và pdf về thiết kế, kiến trúc, hướng dẫn)
│
├── tessdata/                     ← Dữ liệu ngôn ngữ cho Tesseract OCR
├── .streamlit/                   ← Cấu hình Streamlit
└── .venv/                        ← Môi trường Python ảo
```

---

## 4. Cách Ứng Dụng Hoạt Động (Luồng Xử Lý)

### Bước 1 – Người Dùng Tải Tài Liệu Lên
Người dùng kéo thả hoặc chọn file từ thanh sidebar bên trái. Ứng dụng hỗ trợ nhiều file cùng lúc, gồm: PDF, Word (.docx), PowerPoint (.pptx), văn bản (.txt), và Markdown (.md).

### Bước 2 – Đọc và Chia Nhỏ Tài Liệu
- Mỗi file được đọc tùy theo định dạng:
  - **PDF:** Ưu tiên dùng PyMuPDF với thuật toán nhận diện cột (cho PDF 2 cột học thuật), tự động dùng OCR nếu gặp ảnh hoặc trang scan
  - **Word:** Đọc từng đoạn văn, bảng biểu, và ảnh nhúng (có OCR)
  - **PowerPoint:** Đọc từng slide, gộp thành cửa sổ 3 slide chồng nhau để giữ ngữ cảnh
  - **TXT/MD:** Đọc nguyên file
- Sau khi đọc, tài liệu được cắt thành các **đoạn nhỏ (chunk)** khoảng 1000 ký tự, chồng nhau 100 ký tự để tránh mất ngữ cảnh tại ranh giới

### Bước 3 – Nhúng và Lưu Vào Vector Database
Mỗi đoạn nhỏ được mô hình nhúng (embedding model) chuyển thành một chuỗi số (vector). Tất cả vector được lưu vào FAISS index trên đĩa cứng, kèm metadata như: tên file, số trang, ngày tải lên, loại file.

### Bước 4 – Người Dùng Hỏi
Người dùng gõ câu hỏi vào ô chat. Ứng dụng:
1. Kiểm tra xem đây có phải câu hỏi tiếp nối (follow-up) câu trước không
2. Nếu có, viết lại câu hỏi thành câu độc lập rõ ràng hơn (query rewriting)

### Bước 5 – Tìm Kiếm Tài Liệu Liên Quan
Hệ thống dùng **tìm kiếm lai (hybrid search)**:
- **FAISS (ngữ nghĩa):** Tìm các đoạn có ý nghĩa gần nhất với câu hỏi, kể cả khi dùng từ khác nghĩa tương đương
- **BM25 (từ khóa):** Tìm các đoạn có chứa từ khóa chính xác
- Kết quả từ hai nguồn được gộp, loại trùng, rồi **xếp hạng lại (reranking)** bằng mô hình cross-encoder để giữ lại những đoạn liên quan nhất

### Bước 6 – Tạo Câu Trả Lời
Ứng dụng chạy **hai chế độ song song**:

**RAG cơ bản (một vòng):** Lấy top K đoạn liên quan, ghép vào một câu lệnh (prompt) và gửi cho AI, nhận câu trả lời ngay lập tức.

**Co-RAG (đa vòng, chạy nền):** Hệ thống thực hiện nhiều vòng truy xuất:
- Vòng 1: tìm kiếm ban đầu
- Vòng 2..N: AI tự đánh giá xem thông tin đã đủ chưa (SUFFICIENT/CHƯA ĐỦ). Nếu chưa đủ, sinh ra câu hỏi phụ (sub-query) để tìm kiếm thêm
- Khi đã đủ thông tin hoặc đến giới hạn vòng, tổng hợp toàn bộ ngữ cảnh để tạo câu trả lời cuối cùng

### Bước 7 – Người Dùng Chọn Câu Trả Lời
Sau khi RAG cơ bản trả về (nhanh), người dùng có thể chọn lưu câu trả lời đó ngay. Hoặc chờ Co-RAG hoàn tất (chậm hơn nhưng thường chi tiết hơn) rồi mới chọn.

### Bước 8 – Chấm Điểm Tự Tin
Sau mỗi câu trả lời, hệ thống tự chấm **điểm tự tin (1–10)** dựa trên:
- Mức độ trùng từ khóa giữa câu hỏi và câu trả lời
- Mức độ câu trả lời bám sát ngữ cảnh tài liệu
- Độ dài của câu trả lời

---

## 5. Chi Tiết Từng File Quan Trọng

### `src/config.py` – File Cấu Hình Trung Tâm
Chứa toàn bộ thông số mặc định của hệ thống:
- Đường dẫn thư mục dữ liệu, index, lịch sử chat
- Tên ứng dụng: "SmartDoc AI"
- Kích thước chunk mặc định: 1000 ký tự, overlap 100 ký tự
- Số lượng kết quả trả về (top_k): 3
- Model embedding: `paraphrase-multilingual-MiniLM-L12-v2`
- URL Ollama: `http://localhost:11434`
- Model AI mặc định: `qwen2.5:1.5b`
- Danh sách model dự phòng: 1.5b → 3b → 7b
- Model chấm điểm: `qwen2.5:1.5b`

### `src/models.py` – Định Nghĩa Cấu Trúc Dữ Liệu
Chỉ có 2 cấu trúc dữ liệu đơn giản:
- **IngestResult:** Kết quả sau khi xử lý tài liệu – gồm danh sách đường dẫn file, số trang gốc, số chunk tạo ra, và danh sách các chunk
- **IndexBuildResult:** Kết quả sau khi xây dựng FAISS index – gồm tên index, thư mục lưu, số chunk đã đánh chỉ mục

### `src/utils.py` – Hộp Công Cụ Chung (466 dòng)
File tiện ích lớn nhất, dùng ở khắp nơi trong project. Gồm các nhóm hàm:

**Xử lý văn bản:**
- Chuyển tên file có dấu thành tên an toàn (không dấu, không ký tự đặc biệt)
- Bỏ dấu tiếng Việt
- Chuẩn hóa văn bản để so sánh (lowercase, bỏ ký tự đặc biệt)
- Tính điểm trùng từ khóa giữa hai đoạn văn bản
- Loại bỏ các câu/đoạn trùng lặp trong câu trả lời (kể cả trùng gần giống nhau 82%+ Jaccard similarity)
- Làm sạch câu trả lời AI – xóa các tiền tố thừa như "Câu trả lời:", "Answer:", rác từ model

**Lọc theo nguồn tài liệu:**
- Kiểm tra xem một tài liệu có khớp với bộ lọc nguồn không
- Kiểm tra metadata của chunk có khớp các bộ lọc (nguồn, loại file, ngày tải) không
- Phát hiện tài liệu nào được nhắc đến trong câu hỏi ("trong file X...", "tài liệu Y...")
- Tự động thu hẹp bộ lọc nguồn khi câu hỏi đề cập tên file cụ thể
- Phát hiện xung đột: người dùng chọn lọc file A nhưng hỏi về file B
- Phát hiện khi người dùng nhắc đến file không tồn tại trong hệ thống

### `src/presentation/ui_config.py` – Cấu Hình Giao Diện (666 dòng)
Toàn bộ thiết kế giao diện theo phong cách dark mode hiện đại:
- Màu nền: xanh đen đậm (#0b1020, #121a32)
- Màu nhấn: xanh dương sáng (#56c8ff) và tím nhạt (#8f8cff)
- Font chữ: Space Grotesk và Manrope (từ Google Fonts)
- Hiệu ứng glassmorphism (kính mờ) cho các card
- Gradient phức tạp cho nền, sidebar
- Responsive trên màn hình nhỏ (< 840px)
- Các hàm render: banner tiêu đề hero, chip tags, badge model, header sidebar

### `src/presentation/streamlit_app.py` – Giao Diện Chính (1809 dòng)
File lớn nhất project. Toàn bộ logic giao diện người dùng:

**Quản lý trạng thái (session state):**
- Ghi nhớ tài liệu đã tải, index đã xây dựng, qua cả lần tải lại trang (F5)
- Quản lý nhiều phiên chat song song
- Theo dõi model AI đang dùng, model dự phòng nếu lỗi
- Trạng thái đang chờ Co-RAG chạy nền

**Tính năng giao diện:**
- Upload file và ingest tài liệu từ sidebar
- Bộ lọc theo tên file, loại file, ngày tải
- Điều chỉnh thông số: chunk size, chunk overlap, top_k, model AI
- Lựa chọn bật/tắt Co-RAG
- Chat đa phiên: tạo mới, chọn phiên cũ, xóa phiên
- Hiển thị câu trả lời RAG và Co-RAG song song để người dùng chọn
- Nút Pause: dừng Co-RAG giữa chừng và lưu câu trả lời RAG
- Citation tracking: xem nguồn trích dẫn, trang, đoạn trích cụ thể với highlight từ khóa
- Tab "Chunk Benchmark": so sánh nhiều chiến lược chia nhỏ tài liệu khác nhau
- Tab "Truy xuất nâng cao": hiển thị chi tiết chunk nào được lấy ra, so sánh FAISS và BM25
- Lịch sử hoạt động 10 bước gần nhất

**Xử lý lỗi thân thiện:**
- Lỗi bộ nhớ ảo Windows → hướng dẫn tăng paging file
- Lỗi định dạng file → thông báo định dạng hỗ trợ
- Lỗi kết nối Ollama → hướng dẫn kiểm tra Ollama
- Lỗi FAISS index → hướng dẫn ingest lại

**Chạy nền (background thread):**
- Co-RAG chạy trong thread riêng (ThreadPoolExecutor, 2 worker)
- Có thể hủy Co-RAG giữa chừng bằng nút Pause
- Tự phát hiện khi Co-RAG bị gián đoạn do reload app

### `src/application/document_processing_pipeline.py` – Xử Lý Tài Liệu (218 dòng)
Điều phối toàn bộ quá trình nạp tài liệu:
- Gọi hàm đọc file đúng định dạng
- Với PPTX: tăng chunk size lên gấp đôi (2000 ký tự) để giữ slide nguyên vẹn
- Dùng `RecursiveCharacterTextSplitter` của LangChain để cắt chunk
- Áp dụng thuật toán overlap thủ công: kiểm tra từng cặp chunk liên tiếp, nếu không có overlap thì tự chèn đuôi chunk trước vào đầu chunk sau
- Gắn metadata cho từng chunk (tên file, loại file, ngày tải)
- Hỗ trợ nạp nhiều file cùng lúc
- Chức năng đánh giá chiến lược chunking: thử nhiều bộ (chunk_size, chunk_overlap) khác nhau, đo số chunk tạo ra, độ dài trung bình, điểm liên quan với câu hỏi thử nghiệm

### `src/application/corag_chain_manager.py` – Trả Lời Đa Vòng CoRAG (334 dòng)
Trái tim của tính năng Co-RAG (Chain-of-Retrieval Augmented Generation):

**Cách hoạt động:**
- Vòng 1: Lấy câu hỏi gốc → tìm kiếm → thu thập chunk ban đầu
- Vòng 2..max (mặc định 3): AI kiểm tra xem context đã đủ chưa. Nếu chưa đủ, AI tự đề xuất câu hỏi phụ để tìm thêm. Vòng mới dùng câu hỏi phụ để tìm kiếm, kết quả mới được gộp (không trùng) vào pool context tích lũy
- Cuối: Tổng hợp toàn bộ context đã thu thập → tạo câu trả lời cuối

**Chi tiết kỹ thuật:**
- Đánh giá "đủ thông tin" chỉ chấp nhận khi dòng đầu tiên của câu trả lời AI là "SUFFICIENT" (tránh false positive)
- Lọc nhiễu OCR trước khi gửi cho AI đánh giá (xóa nhãn [Nội dung từ ảnh], [Nội dung bổ sung từ ảnh UI]...)
- Giới hạn mỗi chunk tối đa 600 ký tự khi gửi cho AI đánh giá (để prompt gọn)
- Câu hỏi phụ được anchored vào câu hỏi gốc để tránh drift (lạc đề)
- Có thể bị hủy bất cứ lúc nào qua stop_signal

### `src/application/rag_chain_manager.py` – Trả Lời Một Vòng RAG (139 dòng)
Phiên bản đơn giản hơn, chạy nhanh hơn:
- Nhận câu hỏi → tìm kiếm → lấy top K chunk → ghép prompt → gọi AI → trả lời ngay
- Xử lý PPTX đặc biệt: hiển thị "Slide X-Y" thay vì "Trang X" trong citation
- Trả về câu trả lời kèm điểm tự tin và danh sách nguồn

### `src/application/prompt_engineering.py` – Xây Dựng Câu Lệnh AI (188 dòng)
Thiết kế prompt để AI trả lời đúng và đúng ngôn ngữ:
- **Phát hiện ngôn ngữ:** Kiểm tra ký tự tiếng Việt trong câu hỏi để chọn template prompt phù hợp
- **Phát hiện câu hỏi tiếng Anh:** Kiểm tra từ khóa đặc trưng (what, how, why, count, list...)
- **Prompt tiếng Việt:** Ép buộc trả lời tiếng Việt, hướng dẫn AI không bịa thông tin, không lặp lại, trích dẫn tên file, xử lý đúng số liệu
- **Prompt tiếng Anh:** Ngắn gọn hơn, yêu cầu trả lời dựa trên context, trích dẫn file
- **Prompt CoRAG kiểm tra đủ thông tin:** Hướng dẫn AI chỉ trả lời SUFFICIENT hoặc SUB_QUERY:<câu hỏi mới>
- **Xây dựng ngữ cảnh lịch sử chat:** Lấy 4 lượt trò chuyện gần nhất, định dạng thành User:/Assistant:, giới hạn ký tự
- **Làm sạch nhãn OCR** khỏi context trước khi gửi cho AI cuối

### `src/application/query_rewriter.py` – Viết Lại Câu Hỏi (204 dòng)
Giúp AI hiểu đúng câu hỏi tiếp theo:

**Phát hiện câu hỏi tiếp nối (follow-up):**
- Bắt đầu bằng "còn", "vậy còn", "thế còn", "tiếp theo"...
- Chứa từ tham chiếu như "này", "đó", "nó", "it", "that"... và câu ngắn dưới 6 từ
- Chứa vừa từ giải thích ("là sao", "giải thích") vừa từ tham chiếu ("ở trên", "vừa nêu"...)

**Viết lại câu hỏi:**
- Nếu là follow-up: gọi model AI để viết lại thành câu độc lập đầy đủ
- Thử lần lượt các model (1.5b → 3b → 7b) nếu model đầu lỗi
- Nếu AI không viết lại được: dùng heuristic ghép câu hỏi hiện tại với câu hỏi trước

**Truy xuất đa bước (multi-hop):**
- Hop 1: tìm kiếm với câu hỏi gốc
- Trích xuất từ khóa từ kết quả hop 1 (lọc stop words)
- Hop 2: tìm kiếm với câu hỏi gốc mở rộng thêm từ khóa mới
- Gộp và xếp hạng kết quả từ cả 2 hop

### `src/data_layer/faiss_vector_store.py` – Tìm Kiếm Vector (408 dòng)
Trung tâm lưu trữ và tìm kiếm vector:

**Xây dựng và quản lý index:**
- Tạo mới FAISS index từ danh sách chunk và model embedding
- Cập nhật index: thêm chunk mới vào index đã có
- Tải index từ đĩa
- Xóa toàn bộ index và tài liệu gốc

**Lọc chất lượng chunk:**
- Phát hiện chunk là mục lục (có nhiều dấu "..." và số trang cuối dòng)
- Bỏ qua chunk mục lục trừ khi câu hỏi hỏi về mục lục
- Bỏ qua chunk quá ngắn (< 80 ký tự)
- Loại chunk trùng lặp

**Tìm kiếm lai (hybrid search):**
- Dùng MMR (Maximum Marginal Relevance) để tìm đa dạng, không bị trùng
- Dùng similarity search (cosine similarity thuần)
- Dùng BM25 tìm kiếm từ khóa
- Gộp kết quả từ 3 nguồn, loại trùng, xếp hạng lại bằng cross-encoder
- Cân bằng nguồn: ưu tiên lấy ít nhất 1 chunk từ mỗi file khác nhau trước khi lấy thêm từ file đã có

**Xếp hạng (reranking):**
- Ưu tiên dùng cross-encoder (chính xác hơn)
- Fallback về keyword overlap nếu không có cross-encoder
- Phạt chunk là mục lục, chunk quá ngắn

### `src/data_layer/pdf_document_storage.py` – Đọc Tài Liệu (658 dòng)
File phức tạp nhất về đọc tài liệu:

**Đọc PDF nâng cao (load_pdf_advanced):**
- Dùng PyMuPDF đọc từng ký tự với tọa độ chính xác
- Nhận diện cột: phân loại block văn bản vào cột trái (group 1), cột phải (group 2), hoặc toàn chiều rộng (group 0)
- Thuật toán sắp xếp: nếu trang có 2 cột, ưu tiên đọc hết cột trái rồi mới đọc cột phải (column mode), trừ khi >85% block khớp hàng ngang với nhau (row mode – cho bảng biểu)
- OCR ảnh nhúng trong PDF bằng Tesseract tiếng Việt
- Quét toàn trang bằng OCR nếu trang không có văn bản
- Tạo overlap 300 ký tự giữa các trang
- Fallback sang pdfplumber nếu PyMuPDF không đọc được

**Đọc Word (load_docx):**
- Đọc từng đoạn văn
- OCR ảnh nhúng trong Word
- Đọc thêm ảnh từ relationships (header, footer, textbox)
- Đọc bảng biểu: mỗi ô cách nhau bằng " | "

**Đọc PowerPoint (load_pptx):**
- Đọc text từ shape, bảng trong shape, ghi chú slide
- Với file nhiều slide: gộp thành cửa sổ 3 slide chồng nhau (step 2 slide)
- Với file ít slide: 1 Document mỗi slide

**Đọc TXT và Markdown:** Đọc nguyên file UTF-8

**Lưu file upload:** Lưu vào thư mục `data/raw/`

**Gắn metadata:** Mỗi chunk được gắn: tên nguồn, tên file, loại file, thời gian upload, ngày upload

### `src/data_layer/multilingual_mpnet_embeddings.py` – Model Nhúng Văn Bản (76 dòng)
Quản lý model embedding:
- Dùng `@st.cache_resource` để chỉ tải model một lần duy nhất trong session
- Thứ tự thử: model chính → MiniLM-L12-v2 → all-MiniLM-L6-v2
- Phát hiện lỗi bộ nhớ Windows (OS error 1455, paging file too small)
- Chạy trên CPU (không cần GPU)
- Kết quả embedding được normalize (độ dài = 1) để so sánh cosine thuần

### `src/data_layer/conversation_store.py` – Lưu Lịch Sử Chat (79 dòng)
Lưu và tải lịch sử trò chuyện dạng JSON:
- **history.json:** Toàn bộ lịch sử chat theo phiên, kèm thông tin phiên (ID, tiêu đề, thời gian)
- **app_session.json:** Trạng thái index hiện tại (để khôi phục sau F5)
- Migration tự động: nếu tìm thấy định dạng lịch sử cũ, tự chuyển sang định dạng mới có session_id

### `src/model_layer/ollama_inference_engine.py` – Engine AI (163 dòng)
Quản lý việc gọi mô hình AI:
- Kết nối Ollama tại localhost:11434
- Cấu hình: 6 CPU thread, 2560 token context window, 99 GPU layers (tận dụng GPU nếu có)
- Nhiệt độ sinh: 0.1 (gần như tất định, ít ngẫu nhiên)
- **Cơ chế fallback sticky:** Nếu model chính lỗi (OOM, mất kết nối), tự chuyển sang model nhỏ hơn và ghi nhớ trong session để lần sau không thử lại model đã lỗi
- **Danh sách lỗi retryable:** out of memory, connection refused, timed out, service unavailable, llama runner terminated...
- **Chấm điểm tự tin (Self-RAG):** Không gọi AI (để tiết kiệm thời gian), dùng heuristic dựa trên keyword overlap và độ dài câu trả lời. Điểm = (query_alignment × 3.5) + (context_alignment × 4.0) + (length_score × 2.5), clamp về [1, 10]

---

## 6. File Kiểm Thử

### `tests/test_rag_deterministic.py` (150 dòng)
Bộ test tự động kiểm tra các hàm không cần gọi AI:
- Test phát hiện đúng file được nhắc trong câu hỏi (detect_sources)
- Test ưu tiên thu hẹp bộ lọc khi câu hỏi nhắc tên file cụ thể
- Test phát hiện xung đột bộ lọc (lọc file A nhưng hỏi file B)
- Test trích xuất tham chiếu file từ câu hỏi ("tài liệu X có bao nhiêu bài tập")
- Test không trích xuất sai với câu hỏi chung ("tài liệu nào phù hợp...")
- Test giới hạn context scoring không vượt quá 3400 ký tự
- Test phát hiện follow-up query ngắn có đại từ tham chiếu
- Test phân loại ngôn ngữ câu hỏi (tiếng Anh vs tiếng Việt)

---

## 7. Scripts Tiện Ích

### `scripts/inspect_index.py`
Script kiểm tra nội dung FAISS index: xem có bao nhiêu chunk, metadata của các chunk đầu tiên, thử tìm kiếm với một câu hỏi mẫu.

### `scripts/test_multicolumn_pdf.py`
Script kiểm tra việc đọc PDF 2 cột: in ra thứ tự block được nhận diện, so sánh kết quả column mode và row mode.

### `scripts/test_pymupdf_blocks.py`
Script kiểm tra việc trích xuất block văn bản từ PyMuPDF: xem tọa độ từng block, nội dung, kiểm tra spacing giữa các ký tự.

---

## 8. Dữ Liệu Runtime

### `data/raw/`
Thư mục lưu file tài liệu người dùng đã tải lên. Mỗi file giữ nguyên tên gốc.

### `data/index/`
Thư mục lưu FAISS index đã xây dựng. Mỗi tài liệu có một thư mục con tên là tên file (đã bỏ dấu, thay ký tự đặc biệt bằng gạch dưới). Trong đó có file `index.faiss` (dữ liệu vector) và `index.pkl` (metadata).

### `data/chat_history/`
Thư mục lưu lịch sử trò chuyện:
- `history.json`: Tất cả phiên chat với câu hỏi, câu trả lời, điểm tự tin, nguồn trích dẫn
- `app_session.json`: Trạng thái index cuối cùng để khôi phục sau reload

---

## 9. Cấu Hình Và Môi Trường

### `.env.example`
Mẫu file cấu hình có thể thay thế bằng `.env`:
- `OLLAMA_BASE_URL`: URL server Ollama (mặc định localhost:11434)
- `OLLAMA_MODEL`: Model AI dùng (mặc định qwen2.5:7b)
- `APP_TITLE`: Tên hiển thị của ứng dụng
- `DEFAULT_CHUNK_SIZE`, `DEFAULT_CHUNK_OVERLAP`, `DEFAULT_TOP_K`: Thông số chunking và retrieval mặc định

### `requirements.txt`
Các thư viện Python cần cài đặt:
- streamlit (giao diện web)
- langchain, langchain-community, langchain-text-splitters, langchain-ollama (framework AI)
- faiss-cpu (vector database)
- sentence-transformers (embedding model)
- pdfplumber, pypdf (đọc PDF)
- python-docx (đọc Word)
- pymupdf, pymupdf4llm (đọc PDF nâng cao)
- rank-bm25 (tìm kiếm từ khóa)
- python-dotenv (đọc file .env)
- ollama (client Ollama)
- pytesseract, Pillow (OCR)
- python-pptx (đọc PowerPoint)

### `check_tesseract.ps1`
Script PowerShell kiểm tra Tesseract OCR đã cài đúng chưa, thử đọc ảnh mẫu, kiểm tra ngôn ngữ tiếng Việt.

### `tessdata/`
Thư mục chứa file dữ liệu ngôn ngữ cho Tesseract OCR (tiếng Việt: `vie.traineddata`).

---

## 10. Tài Liệu Dự Án (thư mục `documentation/`)

Có 21 file tài liệu tiếng Việt:
- `HUONG-DAN_pymupdf-implementation.md`: Hướng dẫn chi tiết cách implement PyMuPDF
- `chuc-nang-do-an-smartdoc-ai.md`: Danh sách chức năng đồ án
- `co-rag-architecture.md`: Kiến trúc kỹ thuật Co-RAG
- `de-xuat-cai-thien-smartdoc-ai.md`: Đề xuất cải tiến tương lai
- `giai-thich-thuat-ngu.md`: Giải thích các thuật ngữ kỹ thuật
- `huong-dan-chay-project.md`: Hướng dẫn cài đặt và chạy project
- `luong-hoat-dong-chi-tiet-smartdoc-ai.md`: Luồng hoạt động chi tiết của từng tính năng
- `manual-routing-checklist.md`, `manual-routing-checklist-2.md`: Checklist kiểm tra routing
- `old corag_chain_manager.md`: Phiên bản cũ của CoRAG (lưu tham khảo)
- `phan-cong-5-thanh-vien-code-map.md`: Phân công nhiệm vụ cho 5 thành viên nhóm
- `phan-tich-cong-nghe-va-cach-thuc-hien.md`: Phân tích công nghệ và cách thực hiện
- `source-code-architecture.md`: Kiến trúc source code chi tiết
- `tv1-luong-ui-den-cuoi.md`: Luồng UI từ đầu đến cuối
- `yeu-cau-giao-dien-do-an-smartdoc-ai.md`: Yêu cầu giao diện
- `PhatTrienPhanMemMaNguonMo1.pdf`: Tài liệu giảng dạy Phát triển Phần mềm Mã nguồn Mở
- `assignment ossd.txt`: Yêu cầu assignment môn OSSD
- `bare_conf.log`: File log tự động
- `requirements_simplified.txt`: Danh sách thư viện rút gọn
- `test ocr.docx`, `Ôn thi lịch sử Đảng.docx`: File test OCR

---

## 11. Log Và Theo Dõi

### `corag_errors.log`
File log tự động ghi lại các lỗi xảy ra khi Co-RAG chạy nền. Giúp debug mà không cần nhìn vào terminal.

### `streamlit_apppy.out.log`, `streamlit_apppy.err.log`
Log stdout/stderr khi chạy Streamlit (dùng cho monitoring).

### `streamlit_smoke_out.log`, `streamlit_smoke_err.log`
Log từ việc smoke test ứng dụng Streamlit.

---

## 12. Tổng Kết Các Tính Năng Chính

| Tính Năng | Mô Tả |
|-----------|--------|
| Upload đa định dạng | PDF, Word, PowerPoint, TXT, Markdown |
| OCR tự động | Đọc chữ từ ảnh trong PDF và Word bằng Tesseract tiếng Việt |
| PDF 2 cột | Đọc đúng thứ tự cột trái → cột phải cho báo cáo học thuật |
| Tìm kiếm lai | Kết hợp FAISS (ngữ nghĩa) + BM25 (từ khóa) + Cross-encoder reranking |
| RAG cơ bản | Trả lời nhanh 1 vòng |
| Co-RAG đa vòng | Trả lời chậm hơn nhưng toàn diện hơn, tự đánh giá và tìm thêm thông tin |
| Query rewriting | Tự viết lại câu hỏi tiếp nối thành câu độc lập |
| Multi-hop retrieval | Mở rộng tìm kiếm 2 bước để bao phủ thêm nội dung liên quan |
| Đa phiên chat | Tạo và quản lý nhiều cuộc trò chuyện song song |
| Lọc tài liệu | Lọc theo tên file, loại file, ngày tải lên |
| Tự động nhận tên file | Khi câu hỏi nhắc tên file, tự thu hẹp tìm kiếm vào file đó |
| Citation tracking | Xem nguồn trích dẫn, trang, đoạn với highlight từ khóa |
| Điểm tự tin | Chấm điểm 1-10 mỗi câu trả lời |
| Model fallback | Tự chuyển sang model nhỏ hơn khi model lớn hết bộ nhớ |
| Chunk benchmark | So sánh nhiều chiến lược chia nhỏ tài liệu |
| Lịch sử bền vững | Lưu chat qua các lần reload trang |
| Hỗ trợ tiếng Việt | Prompt và câu trả lời ưu tiên tiếng Việt |

---

*Tài liệu này được tạo tự động từ việc quét toàn bộ source code project SmartDoc AI ngày 20/06/2026.*
