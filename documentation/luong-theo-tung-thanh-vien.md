# Luồng Hoạt Động Theo Từng Thành Viên — SmartDoc AI

> Tài liệu này mô tả **chi tiết luồng hoạt động của từng chức năng** mà mỗi thành viên phụ trách, từ khi người dùng thao tác trên UI cho đến khi dữ liệu được xử lý ở Backend và trả kết quả về lại UI.

---

## Tổng quan nhóm

| Thành viên | Số chức năng | Vai trò chính |
|---|---|---|
| **Thịnh** | 6 chức năng | Co-RAG, LLM & Embedder |
| **Thiện** | 7 chức năng | RAG, Retrieval, Rerank & Ingest strategy |
| **Hạnh** | 7 chức năng | UI/UX & Ingestion Flow |

---

## 🟦 THỊNH — Co-RAG, LLM & Embedder (6 chức năng)

Thịnh chịu trách nhiệm về **lõi AI thông minh** của hệ thống: cơ chế hỏi-đáp đa vòng (Co-RAG), tích hợp mô hình ngôn ngữ lớn (LLM), chấm điểm độ tin cậy, và cấu hình bộ nhúng vector (embedder).

---

### Chức năng 1 — `CoRAGChainManager` (Điều phối Co-RAG đa vòng)

**File:** `src/application/corag_chain_manager.py`

**Mô tả:**
Co-RAG (Corrective RAG) là cơ chế hỏi-đáp nâng cao: thay vì chỉ tìm kiếm 1 lần, hệ thống tự đánh giá xem context thu được có đủ không, nếu không đủ thì tự sinh thêm câu hỏi phụ (sub-query) để truy xuất thêm thông tin.

**Luồng hoạt động:**

```
[UI] User nhập câu hỏi trong tab Q&A
        ↓
[streamlit_app.py] Khởi tạo CoRAGChainManager:
    co_manager = CoRAGChainManager(
        index_dir=last_index_dir,
        model_engine=model_engine,
        top_k=int(top_k)
    )
        ↓
[corag_chain_manager.py] co_manager.ask(question=qa_query)
        ↓
    Vòng 1:
    ├── Gọi retrieval → tìm kiếm các đoạn văn bản liên quan
    ├── Gọi build_corag_sufficiency_check_prompt(context, question)
    ├── Gửi prompt lên LLM → LLM đánh giá: context đủ hay chưa?
    │
    ├── [Nếu KHÔNG ĐỦ] → sinh sub_query mới
    │       ↓
    │   Vòng 2, 3, ...:
    │   ├── Truy xuất thêm theo sub_query
    │   ├── Tổng hợp context mới vào context cũ
    │   └── Tiếp tục kiểm tra đủ/không đủ
    │
    └── [Khi ĐỦ hoặc đạt max vòng]
            ↓
        Gọi build_corag_final_prompt(full_context, question)
            ↓
        Gửi lên LLM → sinh câu trả lời cuối cùng
            ↓
        Gọi self_rag_confidence_score() → tính điểm tin cậy
        ↓
[UI] Hiển thị:
    ├── Câu trả lời Co-RAG
    ├── Điểm tin cậy (x/10)
    ├── Tổng số vòng đã chạy
    └── Danh sách sub-query từng vòng
```

---

### Chức năng 2 — `OllamaInferenceEngine.generate` (Tích hợp LLM)

**File:** `src/model_layer/ollama_inference_engine.py`

**Mô tả:**
Đây là lớp giao tiếp với mô hình ngôn ngữ lớn (LLM) chạy cục bộ qua Ollama. Thịnh phụ trách tích hợp, xử lý fallback khi LLM lỗi, và tối ưu việc gọi model.

**Luồng hoạt động:**

```
[RAGChainManager hoặc CoRAGChainManager] Có prompt cần gửi lên LLM
        ↓
[ollama_inference_engine.py] OllamaInferenceEngine.generate(prompt)
        ↓
    ├── Gửi HTTP request đến Ollama local server
    ├── Nhận streaming response từ LLM
    ├── [Nếu lỗi kết nối / timeout] → fallback: trả về thông báo lỗi rõ ràng
    └── [Nếu thành công] → trả về chuỗi văn bản kết quả
        ↓
[Caller] Nhận kết quả text từ LLM để tiếp tục xử lý
```

---

### Chức năng 3 — `self_rag_confidence_score` (Chấm điểm độ tin cậy)

**File:** `src/model_layer/ollama_inference_engine.py`

**Mô tả:**
Sau khi LLM tạo ra câu trả lời, hệ thống tự chấm điểm độ tin cậy của câu trả lời đó bằng cách gửi thêm một prompt đánh giá.

**Luồng hoạt động:**

```
[CoRAGChainManager] Câu trả lời đã được sinh ra
        ↓
[ollama_inference_engine.py] self_rag_confidence_score(answer, context, question)
        ↓
    ├── Xây dựng prompt đánh giá:
    │       "Dựa trên context và câu hỏi, câu trả lời này
    │        đáng tin cậy bao nhiêu? (0-10)"
    ├── Gửi prompt lên LLM
    ├── Parse kết quả → lấy điểm số (float 0.0 – 10.0)
    └── Kết hợp với _heuristic_confidence_score() nếu cần blending
        ↓
[UI] Hiển thị điểm tin cậy dạng "8.5 / 10"
```

---

### Chức năng 4 — `search_similar_chunks` (Tìm kiếm Hybrid FAISS + BM25)

**File:** `src/data_layer/faiss_vector_store.py`

**Mô tả:**
Thịnh tối ưu hàm tìm kiếm kết hợp (hybrid search): vừa dùng vector similarity (FAISS), vừa dùng BM25 (từ khóa), sau đó rerank kết quả bằng cross-encoder.

**Luồng hoạt động:**

```
[streamlit_app.py] User nhập query + top_k + metadata filter
        ↓
search_similar_chunks(query, top_k, use_rerank=True, filter=...)
        ↓
    ├── [Nhánh 1 — FAISS vector search]
    │       MMR (Maximal Marginal Relevance) → tránh kết quả trùng lặp
    │       + similarity search thông thường
    │
    ├── [Nhánh 2 — BM25 keyword search]
    │       Tìm kiếm theo từ khóa BM25 truyền thống
    │
    ├── Gộp kết quả 2 nhánh → deduplicate (loại bỏ trùng lặp)
    │
    └── [Nếu use_rerank=True] → gọi rerank_docs() (của Thiện)
                → Cross-encoder rerank
        ↓
[UI] Trả về danh sách chunks đã được xếp hạng để hiển thị
```

---

### Chức năng 5 — `build_corag_final_prompt` & `build_rag_prompt` (Kỹ thuật Prompt)

**File:** `src/application/prompt_engineering.py`

**Mô tả:**
Thịnh thiết kế các hàm xây dựng prompt chuẩn để gửi lên LLM, đảm bảo: ràng buộc ngôn ngữ (trả lời tiếng Việt/tiếng Anh đúng ngôn ngữ câu hỏi), chống lặp câu, và cấu trúc trả lời rõ ràng.

**Luồng hoạt động:**

```
[RAGChainManager / CoRAGChainManager] Cần tạo prompt gửi LLM
        ↓
    ├── [Basic RAG] → build_rag_prompt(question, contexts)
    │       Tạo prompt dạng:
    │       "Dựa vào các đoạn văn sau: [contexts]
    │        Hãy trả lời câu hỏi: [question]
    │        Lưu ý: Trả lời bằng ngôn ngữ của câu hỏi,
    │               không lặp lại câu, có cấu trúc rõ ràng."
    │
    └── [Co-RAG] → build_corag_final_prompt(question, full_context)
            Tạo prompt tổng hợp từ nhiều vòng context:
            "Dựa vào toàn bộ context thu thập qua nhiều vòng:
             [full_context]
             Hãy trả lời đầy đủ: [question]"
        ↓
[LLM Engine] Nhận prompt → sinh câu trả lời
```

---

### Chức năng 6 — `build_embedder` (Cấu hình Embedder đa ngôn ngữ)

**File:** `src/data_layer/multilingual_mpnet_embeddings.py`

**Mô tả:**
Embedder chuyển đổi văn bản thành vector số để lưu vào FAISS. Thịnh cấu hình model `paraphrase-multilingual-mpnet-base-v2` hỗ trợ tiếng Việt và tiếng Anh. (Nhận bàn giao từ thành viên Tiến đã nghỉ.)

**Luồng hoạt động:**

```
[Khi khởi động hệ thống hoặc build index]
        ↓
build_embedder(model_name="paraphrase-multilingual-mpnet-base-v2")
        ↓
    ├── Tải model từ HuggingFace (hoặc cache local)
    ├── Cấu hình batch_size, device (CPU/GPU)
    └── Trả về embedder object
        ↓
[faiss_vector_store.py] Sử dụng embedder để:
    ├── Embed các chunks văn bản → vector → lưu vào FAISS index
    └── Embed query của user → vector → tìm kiếm trong FAISS
```

---

## 🟩 THIỆN — RAG, Retrieval, Rerank & Ingest Strategy (7 chức năng)

Thiện chịu trách nhiệm về **Basic RAG**, **hệ thống retrieval và reranking**, **xử lý câu hỏi hội thoại**, và **xây dựng/cập nhật FAISS index** cùng chiến lược chunking tài liệu.

---

### Chức năng 1 — `RAGChainManager.ask` (Basic RAG 1 vòng)

**File:** `src/application/rag_chain_manager.py`

**Mô tả:**
Basic RAG là luồng hỏi-đáp đơn giản nhất: tìm kiếm 1 lần → tạo prompt → gửi LLM → trả lời.

**Luồng hoạt động:**

```
[UI] User nhập câu hỏi trong tab Q&A
        ↓
[streamlit_app.py] Khởi tạo:
    manager = RAGChainManager(
        index_dir=last_index_dir,
        model_engine=model_engine
    )
    manager.ask(question=qa_query)
        ↓
[rag_chain_manager.py] RAGChainManager.ask(question)
        ↓
    ├── [Nếu có lịch sử chat] → gọi query_rewriter (của Thiện)
    │       để rewrite câu hỏi hiểu được ngữ cảnh
    ├── Gọi search_similar_chunks() → lấy top_k chunks liên quan
    ├── Thu thập contexts từ chunks
    ├── Gọi build_rag_prompt(question, contexts) (của Thịnh)
    └── Gọi model_engine.generate(prompt) → nhận câu trả lời
        ↓
[UI] Hiển thị:
    ├── Câu trả lời Basic RAG
    └── Nguồn trích dẫn (sources)
```

---

### Chức năng 2 — `rerank_docs` (Cross-Encoder Reranking)

**File:** `src/data_layer/faiss_vector_store.py`

**Mô tả:**
Sau khi tìm kiếm vector, các kết quả được rerank bằng cross-encoder (mô hình so sánh cặp câu hỏi-đoạn văn) để tăng độ chính xác. Thiện cũng cân bằng kết quả theo nguồn tài liệu (balance by source).

**Luồng hoạt động:**

```
[search_similar_chunks()] Có danh sách docs chưa xếp hạng tốt
        ↓
rerank_docs(query, docs, top_k)
        ↓
    ├── Load cross-encoder model (ms-marco-MiniLM hoặc tương đương)
    ├── Với mỗi doc:
    │       → Tạo cặp (query, doc.page_content)
    │       → Cross-encoder chấm điểm relevance
    ├── Sắp xếp docs theo điểm giảm dần
    ├── Balance by source:
    │       → Đảm bảo kết quả không bị thiên lệch 1 file duy nhất
    │       → Phân bổ kết quả từ nhiều nguồn tài liệu khác nhau
    └── Trả về top_k docs đã rerank
        ↓
[Caller] Nhận docs chất lượng cao hơn để hiển thị/tổng hợp
```

---

### Chức năng 3 — `search_vector_only_chunks` (Baseline Vector Retrieval)

**File:** `src/data_layer/faiss_vector_store.py`

**Mô tả:**
Đây là baseline đơn giản nhất: chỉ dùng vector similarity, không BM25, không rerank. Dùng để so sánh với hybrid search trên UI.

**Luồng hoạt động:**

```
[streamlit_app.py] Gọi:
    vector_only_docs = search_vector_only_chunks(
        query, index_dir, top_k, filter
    )
        ↓
[faiss_vector_store.py] search_vector_only_chunks()
        ↓
    ├── Embed query thành vector (dùng build_embedder của Thịnh)
    ├── FAISS similarity search: tìm top_k vectors gần nhất
    ├── [Tùy chọn] rerank nhẹ
    └── Trả về danh sách chunks
        ↓
[UI] Hiển thị trong tab "Vector-only Baseline"
     để người dùng so sánh với kết quả Hybrid
```

---

### Chức năng 4 — `rewrite_query_with_history` & `is_follow_up_query` (Xử lý câu hỏi hội thoại)

**File:** `src/application/query_rewriter.py`

**Mô tả:**
Khi người dùng hỏi liên tiếp nhiều câu (ví dụ: "Còn tác giả thứ hai?"), hệ thống phải hiểu "tác giả thứ hai" là của tài liệu nào. Thiện xây dựng module tự động phát hiện câu follow-up và rewrite thành câu độc lập đầy đủ.

**Luồng hoạt động:**

```
[RAGChainManager.ask()] Có câu hỏi mới + lịch sử chat
        ↓
is_follow_up_query(question, chat_history)
        ↓
    ├── [Không phải follow-up] → giữ nguyên câu hỏi gốc
    └── [Là follow-up] → gọi rewrite_query_with_history()
            ↓
        rewrite_query_with_history(question, chat_history)
            ├── Lấy N câu gần nhất từ chat_history
            ├── Xây dựng prompt rewrite:
            │       "Dựa vào lịch sử hội thoại: [history]
            │        Hãy viết lại câu hỏi sau thành câu độc lập,
            │        đầy đủ ngữ cảnh: [question]"
            ├── Gọi LLM → nhận câu hỏi đã được rewrite
            └── Trả về câu hỏi mới (standalone)
        ↓
[RAGChainManager] Dùng câu hỏi đã rewrite để tìm kiếm
```

---

### Chức năng 5 — `_heuristic_confidence_score` (Đánh giá heuristic)

**File:** `src/model_layer/ollama_inference_engine.py`

**Mô tả:**
Bổ sung cho `self_rag_confidence_score` của Thịnh, đây là phương pháp đánh giá nhanh dựa trên heuristic (quy tắc đơn giản), sau đó blending 2 điểm để ra điểm cuối cùng.

**Luồng hoạt động:**

```
[Sau khi LLM sinh câu trả lời]
        ↓
_heuristic_confidence_score(answer, context, question)
        ↓
    ├── Kiểm tra độ dài câu trả lời (quá ngắn → điểm thấp)
    ├── Kiểm tra sự xuất hiện của từ khóa từ câu hỏi trong câu trả lời
    ├── Kiểm tra câu trả lời có chứa từ không chắc chắn không
    │       ("tôi không biết", "không tìm thấy"...)
    └── Tính điểm heuristic (0.0 – 10.0)
        ↓
[self_rag_confidence_score] Blending:
    final_score = α * llm_score + (1-α) * heuristic_score
        ↓
[UI] Hiển thị điểm tin cậy cuối cùng
```

---

### Chức năng 6 — `build_and_save_faiss_index` & `update_faiss_index` (Xây dựng FAISS Index)

**File:** `src/data_layer/faiss_vector_store.py`

**Mô tả:**
Sau khi tài liệu được chunk và embed thành vectors, Thiện phụ trách xây dựng FAISS index từ đầu hoặc cập nhật index hiện có khi có file mới. (Nhận bàn giao từ thành viên Tiến đã nghỉ.)

**Luồng hoạt động:**

```
[Sau khi ingest_document() xử lý xong chunks]
        ↓
    ├── [Lần đầu, chưa có index]
    │   build_and_save_faiss_index(chunks, embedder, index_dir, index_name)
    │       ├── Embed tất cả chunks → tạo ma trận vectors
    │       ├── Khởi tạo FAISS IndexFlatL2 (hoặc IndexIVFFlat)
    │       ├── Thêm tất cả vectors vào index
    │       └── Lưu index xuống disk (index_dir/index_name.faiss)
    │
    └── [Đã có index, upload thêm file]
        update_faiss_index(new_chunks, embedder, index_dir, index_name)
            ├── Load index hiện có từ disk
            ├── Embed chunks mới → vectors mới
            ├── Thêm vectors mới vào index cũ (merge)
            └── Lưu lại index đã cập nhật
        ↓
[UI] Thông báo "Index đã được tạo/cập nhật thành công"
```

---

### Chức năng 7 — `ingest_document` (Chiến lược Chunking & Enrich Metadata)

**File:** `src/application/document_processing_pipeline.py`

**Mô tả:**
Sau khi file được lưu, `ingest_document` xử lý từng file: đọc nội dung, chia nhỏ thành chunks, làm giàu metadata cho từng chunk. (Nhận bàn giao từ thành viên Tiến đã nghỉ.)

**Luồng hoạt động:**

```
[ingest_multiple_uploaded_files()] Gọi cho từng file
        ↓
ingest_document(file_path, chunk_size, chunk_overlap)
        ↓
    ├── load_documents(file_path) (của Hạnh)
    │       → Đọc file PDF/DOCX → list[Document]
    │
    ├── RecursiveCharacterTextSplitter.split_documents()
    │       ├── Chia theo chunk_size (mặc định 1000 ký tự)
    │       ├── Overlap chunk_overlap (mặc định 150 ký tự)
    │       └── Tạo ra list[Chunk]
    │
    └── enrich_chunks_metadata(chunks, file_path) (của Hạnh)
            ├── Thêm metadata: source (tên file), file_type (pdf/docx)
            ├── Thêm upload_date, chunk_index, total_chunks
            └── Trả về chunks đã được làm giàu metadata
        ↓
[Tiếp theo] → build_and_save_faiss_index() hoặc update_faiss_index()
```

---

## 🟨 HẠNH — UI/UX & Ingestion Flow (7 chức năng)

Hạnh chịu trách nhiệm về **toàn bộ giao diện người dùng (UI)**, **luồng nhập tài liệu**, **lưu trữ dữ liệu**, và **kiểm thử hệ thống**.

---

### Chức năng 1 — `_render_chat_sidebar` (Giao diện Sidebar)

**File:** `src/presentation/streamlit_app.py`

**Mô tả:**
Sidebar là bảng điều khiển chính của ứng dụng. Hạnh phụ trách toàn bộ UI sidebar: upload file, cấu hình tham số, các nút điều khiển.

**Luồng hoạt động:**

```
[Khi app khởi động] Streamlit render sidebar
        ↓
_render_chat_sidebar()
        ↓
    ├── [Section: Upload tài liệu]
    │       st.file_uploader(accept_multiple_files=True, type=["pdf","docx"])
    │       st.number_input("Chunk Size", value=1000)
    │       st.number_input("Chunk Overlap", value=150)
    │       st.button("Ingest và tạo FAISS index")
    │           → [Khi bấm] Gọi ingest_multiple_uploaded_files()
    │
    ├── [Section: Retrieval Demo]
    │       st.text_input("Nhập query để tìm kiếm")
    │       st.number_input("Top K", value=5)
    │       st.multiselect("Lọc theo nguồn", available_sources)
    │       st.button("Tìm kiếm") → Gọi search functions
    │
    ├── [Nút: Clear History]
    │       → Xóa lịch sử chat trong session_state
    │       → Gọi save_app_session() để lưu trạng thái mới
    │
    └── [Nút: Clear Vector Store]
            → Xóa toàn bộ FAISS index trên disk
            → Reset session_state liên quan đến index
```

---

### Chức năng 2 — `_append_chat` & `save_persistent_history` (Lưu lịch sử chat)

**Files:**
- `src/presentation/streamlit_app.py` — `_append_chat`
- `src/data_layer/conversation_store.py` — `save_persistent_history`
 
**Mô tả:**
Mỗi khi user hỏi và AI trả lời, hệ thống phải lưu lại lịch sử để: hiển thị lại lịch sử chat và hỗ trợ query rewriter nhận biết ngữ cảnh hội thoại.

**Luồng hoạt động:**

```
[Sau khi AI trả lời xong]
        ↓
_append_chat(role="user", content=question)
_append_chat(role="assistant", content=answer)
        ↓
    ├── Thêm message mới vào st.session_state["chat_history"]
    └── Gọi save_persistent_history()
            ↓
        [conversation_store.py] save_persistent_history(chat_history)
            ├── Serialize chat_history → JSON
            ├── Lưu vào file local (ví dụ: .smartdoc_history.json)
            └── [Khi F5 reload] → load lại history từ file
        ↓
[UI] Chat history được hiển thị đầy đủ
     ngay cả khi reload trang
```

---

### Chức năng 3 — `_render_sources` (Hiển thị nguồn trích dẫn)

**File:** `src/presentation/streamlit_app.py`

**Mô tả:**
Sau khi AI trả lời, hệ thống hiển thị rõ ràng những đoạn văn bản nào từ tài liệu nào đã được dùng để tổng hợp câu trả lời (citation/trích dẫn nguồn).

**Luồng hoạt động:**

```
[Sau khi nhận câu trả lời + danh sách source docs]
        ↓
_render_sources(source_docs)
        ↓
    ├── Với mỗi source doc:
    │       ├── Hiển thị tên file nguồn (metadata["source"])
    │       ├── Hiển thị số trang (nếu có)
    │       ├── Hiển thị đoạn trích ngắn (preview 200 ký tự)
    │       └── Hiển thị điểm relevance score
    │
    ├── Nhóm theo tên file để dễ đọc
    └── Dùng st.expander() để gọn gàng, click để mở rộng
        ↓
[UI] Người dùng thấy rõ câu trả lời được tổng hợp từ đâu
     → Tăng độ tin cậy và minh bạch của hệ thống
```

---

### Chức năng 4 — `inspect_index.py` & Test Helpers (Script kiểm tra & Test)

**Files:**
- `scripts/inspect_index.py`
- `tests/test_rag_deterministic.py`

**Mô tả:**
Hạnh phụ trách các công cụ kiểm tra: script xem nội dung FAISS index và các test case kiểm tra tính đúng đắn của pipeline RAG.

**Luồng hoạt động:**

```
[Developer muốn kiểm tra index]
        ↓
python scripts/inspect_index.py --index_dir=./data/faiss_index
        ↓
    ├── Load FAISS index từ disk
    ├── In ra: số lượng vectors, dimension
    ├── Thực hiện sample query → in top-5 kết quả
    └── Kiểm tra metadata của từng chunk

[Chạy test tự động]
        ↓
pytest tests/test_rag_deterministic.py
        ↓
    ├── Test 1: Upload file → ingest → kiểm tra index có vectors
    ├── Test 2: Query → kiểm tra trả về đúng số chunks
    ├── Test 3: Q&A → kiểm tra câu trả lời không rỗng
    └── Test 4: Clear history → kiểm tra session_state reset
```

---

### Chức năng 5 — Smoke Test UI (Kiểm thử luồng Q&A)

**Mô tả:**
Hạnh chạy Streamlit smoke test để đảm bảo toàn bộ luồng từ UI → BE → UI hoạt động đúng trước khi demo/release.

**Luồng hoạt động:**

```
[Môi trường test]
        ↓
streamlit run app.py → App khởi động
        ↓
Smoke test thủ công / tự động:
    ├── Bước 1: Upload 1 file PDF test
    ├── Bước 2: Bấm "Ingest" → kiểm tra thông báo thành công
    ├── Bước 3: Nhập query → kiểm tra 3 tab kết quả xuất hiện
    ├── Bước 4: Nhập câu hỏi Q&A → kiểm tra có câu trả lời
    ├── Bước 5: Kiểm tra sources hiển thị đúng
    └── Bước 6: Bấm Clear History → kiểm tra chat reset
        ↓
Báo cáo: Pass/Fail cho từng bước
```

---

### Chức năng 6 — `ingest_multiple_uploaded_files` (Pipeline Ingest nhiều file)

**File:** `src/application/document_processing_pipeline.py`

**Mô tả:**
Đây là điểm vào chính của quá trình nhập tài liệu: điều phối việc xử lý nhiều file cùng lúc, gọi các bước save → load → chunk → embed → index. (Nhận bàn giao từ thành viên Tiến đã nghỉ.)

**Luồng hoạt động:**

```
[UI] User upload nhiều file + bấm "Ingest"
        ↓
ingest_multiple_uploaded_files(
    uploaded_files=[A.docx, B.pdf],
    chunk_size=1000,
    chunk_overlap=100
)
        ↓
    Với mỗi file trong uploaded_files:
    ├── save_uploaded_file(file) (của Hạnh)
    │       → Lưu file tạm vào disk
    │
    ├── ingest_document(file_path, chunk_size, chunk_overlap) (của Thiện)
    │       → Load → Split → Enrich metadata
    │
    └── Tổng hợp kết quả (tên file, số chunks, status)
        ↓
    Sau khi xử lý tất cả file:
    ├── Gọi build_and_save_faiss_index() hoặc update_faiss_index() (Thiện)
    └── Trả về ingest_result (dict: {file: status})
        ↓
[UI] Cập nhật session_state:
    ├── last_index_dir, last_index_name
    ├── available_sources (danh sách file đã ingest)
    ├── available_file_types, available_upload_dates
    └── Gọi save_app_session() → lưu để F5 không mất
```

---

### Chức năng 7 — `save_uploaded_file` & `load_documents` (Lưu và Đọc file)

**File:** `src/data_layer/pdf_document_storage.py`

**Mô tả:**
Hai hàm cơ bản nhưng quan trọng: lưu file tải lên vào disk và đọc nội dung file (PDF/DOCX) thành danh sách Document object. (Nhận bàn giao từ thành viên Tiến đã nghỉ.)

**Luồng hoạt động:**

```
[ingest_multiple_uploaded_files()] Có file từ UI
        ↓
save_uploaded_file(uploaded_file)
        ↓
    ├── Xác định thư mục lưu (ví dụ: ./data/uploaded/)
    ├── Ghi binary content của file xuống disk
    ├── Trả về đường dẫn file đã lưu (file_path)
    └── Xử lý trùng tên file (đổi tên nếu cần)
        ↓
load_documents(file_path)
        ↓
    ├── [Nếu là .pdf]  → PyMuPDF/PyPDF2 đọc từng trang
    │       → Tạo Document(page_content=text, metadata={page: N})
    │
    ├── [Nếu là .docx] → python-docx đọc từng paragraph
    │       → Tạo Document(page_content=text, metadata={...})
    │
    └── Trả về list[Document]
        ↓
[ingest_document()] Nhận list[Document] để tiếp tục xử lý
```

---

## Sơ đồ tổng quan luồng cộng tác giữa 3 thành viên

```
                        ┌─────────────────────┐
                        │   USER (Streamlit)  │
                        └──────────┬──────────┘
                                   │
                     ┌─────────────▼──────────────┐
                     │   HẠNH — UI/UX Layer        │
                     │  _render_chat_sidebar()     │
                     │  _append_chat()             │
                     │  _render_sources()          │
                     │  ingest_multiple_files()    │
                     │  save_uploaded_file()       │
                     │  load_documents()           │
                     └──┬──────────────────────┬──┘
                        │                      │
           ┌────────────▼──────┐    ┌──────────▼──────────────┐
           │ THIỆN — App Layer │    │ THỊNH — AI/Model Layer  │
           │ RAGChainManager   │    │ CoRAGChainManager       │
           │ rewrite_query     │    │ OllamaInferenceEngine   │
           │ rerank_docs       │    │ self_rag_confidence      │
           │ search_vector_only│    │ build_corag_final_prompt │
           │ ingest_document   │    │ search_similar_chunks   │
           │ build_faiss_index │    │ build_embedder          │
           └────────────┬──────┘    └──────────┬──────────────┘
                        │                      │
                        └──────────┬───────────┘
                                   │
                     ┌─────────────▼──────────────┐
                     │     FAISS Index & LLM       │
                     │   (Ollama local server)     │
                     └────────────────────────────┘
```

---

## Bảng tóm tắt nhanh

| Thành viên | Chức năng | File chính | Mô tả ngắn |
|---|---|---|---|
| **Thịnh** | CoRAGChainManager | `corag_chain_manager.py` | Điều phối RAG đa vòng |
| **Thịnh** | OllamaInferenceEngine.generate | `ollama_inference_engine.py` | Tích hợp LLM Ollama |
| **Thịnh** | self_rag_confidence_score | `ollama_inference_engine.py` | Chấm điểm tin cậy LLM |
| **Thịnh** | search_similar_chunks | `faiss_vector_store.py` | Hybrid FAISS + BM25 |
| **Thịnh** | build_corag_final_prompt, build_rag_prompt | `prompt_engineering.py` | Kỹ thuật xây dựng prompt |
| **Thịnh** | build_embedder | `multilingual_mpnet_embeddings.py` | Embedder đa ngôn ngữ |
| **Thiện** | RAGChainManager.ask | `rag_chain_manager.py` | Basic RAG 1 vòng |
| **Thiện** | rerank_docs | `faiss_vector_store.py` | Cross-encoder reranking |
| **Thiện** | search_vector_only_chunks | `faiss_vector_store.py` | Baseline vector retrieval |
| **Thiện** | rewrite_query_with_history | `query_rewriter.py` | Xử lý câu hỏi hội thoại |
| **Thiện** | _heuristic_confidence_score | `ollama_inference_engine.py` | Đánh giá heuristic |
| **Thiện** | build_and_save_faiss_index, update_faiss_index | `faiss_vector_store.py` | Xây dựng FAISS index |
| **Thiện** | ingest_document | `document_processing_pipeline.py` | Chunking & enrich metadata |
| **Hạnh** | _render_chat_sidebar | `streamlit_app.py` | UI sidebar toàn bộ |
| **Hạnh** | _append_chat, save_persistent_history | `streamlit_app.py`, `conversation_store.py` | Lưu lịch sử chat |
| **Hạnh** | _render_sources | `streamlit_app.py` | Hiển thị nguồn trích dẫn |
| **Hạnh** | inspect_index.py, test_rag_deterministic.py | `scripts/`, `tests/` | Script kiểm tra & test |
| **Hạnh** | Smoke test UI | — | Kiểm thử luồng Q&A |
| **Hạnh** | ingest_multiple_uploaded_files | `document_processing_pipeline.py` | Pipeline ingest nhiều file |
| **Hạnh** | save_uploaded_file, load_documents | `pdf_document_storage.py` | Lưu và đọc file |

---

*Tài liệu được tạo dựa trên: `phan-cong-5-thanh-vien-code-map.md` — cập nhật lần cuối 2026-06-20*
