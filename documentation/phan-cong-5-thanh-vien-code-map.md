# Phan cong 5 thanh vien + co che chay tu UI den BE (ban theo cau truc moi)

## 1) Muc tieu tai lieu

- Mo ta duoc luong chay thuc te tu UI den Backend va quay lai UI.
- Chi ro ham nao goi ham nao trong cau truc moi `app.py` + `src/*`.
- Chia dung 20 chuc nang (10 cot loi + 10 phat trien), moi thanh vien 4 chuc nang.

---

## 2) Cau truc moi cua du an

- Entry point: `app.py`
- Presentation layer: `src/presentation/streamlit_app.py`, `src/presentation/ui_config.py`
- Application layer: `src/application/*`
- Data layer: `src/data_layer/*`
- Model layer: `src/model_layer/*`

Luu y: Toan bo tham chieu `app/main.py`, `app/rag_pipeline.py`, `app/document_loader.py` trong ban cu da khong con dung.

---

## 3) Luong tong tu UI -> BE (ban moi)

### 3.1 Luong A: Upload nhieu file va tao/cap nhat FAISS

Buoc 1. User thao tac o sidebar trong `src/presentation/streamlit_app.py`:

- Upload file (`accept_multiple_files=True`, ho tro PDF/DOCX)
- Nhap `chunk_size`, `chunk_overlap`
- Bam nut `Ingest va tao FAISS index`

Buoc 2. Main goi pipeline ingest:

```python
ingest_result = ingest_multiple_uploaded_files(
    uploaded_files=uploaded_files,
    chunk_size=int(chunk_size),
    chunk_overlap=int(chunk_overlap),
)
```

Buoc 3. Application layer xu ly ingest:

- `src/application/document_processing_pipeline.py::ingest_multiple_uploaded_files`
- moi file se qua:
  - `src/data_layer/pdf_document_storage.py::save_uploaded_file`
  - `src/application/document_processing_pipeline.py::ingest_document`
  - `src/data_layer/pdf_document_storage.py::load_documents`
  - `RecursiveCharacterTextSplitter.split_documents`
  - `src/data_layer/pdf_document_storage.py::enrich_chunks_metadata`

Buoc 4. Data layer tao hoac cap nhat index:

- Tao moi: `src/data_layer/faiss_vector_store.py::build_and_save_faiss_index`
- Cap nhat them: `src/data_layer/faiss_vector_store.py::update_faiss_index`

Buoc 5. UI cap nhat state:

- `last_index_dir`, `last_index_name`, `last_uploaded_file`
- `available_sources`, `available_file_types`, `available_upload_dates`
- luu session F5 qua `save_app_session(...)`

---

### 3.2 Luong B: Retrieval demo (hybrid/bi-encoder/vector-only)

Buoc 1. User nhap query + top_k + metadata filter o sidebar.

Buoc 2. Main goi 3 nhanh retrieve trong `src/presentation/streamlit_app.py`:

```python
docs = search_similar_chunks(..., use_rerank=True)
bi_encoder_docs = search_similar_chunks(..., use_rerank=False)
vector_only_docs = search_vector_only_chunks(...)
```

Buoc 3. Backend retrieval:

- `src/data_layer/faiss_vector_store.py::search_similar_chunks`
  - MMR + similarity + BM25
  - deduplicate
  - rerank cross-encoder (neu bat)
- `src/data_layer/faiss_vector_store.py::search_vector_only_chunks`
  - chi similarity vector + rerank

Buoc 4. UI render 3 tab so sanh:

- Hybrid + CrossEncoder
- Hybrid Bi-encoder
- Vector-only Baseline

---

### 3.3 Luong C: Q&A voi Basic RAG va Co-RAG

Buoc 1. User nhap cau hoi trong tab Q&A.

Buoc 2. Main khoi tao model + manager:

```python
model_engine = OllamaInferenceEngine(...)
manager = RAGChainManager(index_dir=last_index_dir, model_engine=model_engine)
co_manager = CoRAGChainManager(index_dir=last_index_dir, model_engine=model_engine, top_k=int(top_k))
```

Buoc 3. Chay 2 nhanh:

- Basic: `RAGChainManager.ask(...)`
- Co-RAG: `CoRAGChainManager.ask(...)`

Buoc 4. Co-RAG advanced:

- Danh gia du/khong du context (`build_corag_sufficiency_check_prompt`)
- Sinh `sub_query` va truy xuat them theo vong
- Tong hop context va sinh dap an cuoi
- Cham diem tin cay qua `self_rag_confidence_score`

Buoc 5. UI hien thi:

- cau tra loi
- diem tin cay
- so vong Co-RAG va sub-query moi vong

---

### 4) Bảng phân công 20 chức năng — 3 thành viên

Nguyên tắc phân công:

- Nhóm có 3 thành viên: `Thịnh`, `Hạnh`, `Thiện` (đã loại bỏ thành viên `Tiến`, chia đều 5 công việc của Tiến cho 3 thành viên còn lại).
- Các thành viên đảm nhiệm từ 6 đến 7 chức năng để hoàn thành toàn bộ 20 chức năng của dự án.

## Thịnh (6 chức năng — Co-RAG, LLM & Embedder)

- `src/application/corag_chain_manager.py::CoRAGChainManager` — triển khai, điều phối vòng truy xuất đa vòng và đánh giá đủ/không đủ.
- `src/model_layer/ollama_inference_engine.py::OllamaInferenceEngine.generate` — tích hợp LLM, fallback và tối ưu gọi model.
- `src/model_layer/ollama_inference_engine.py::self_rag_confidence_score` — triển khai Self-RAG scoring và tối ưu prompt chấm điểm.
- `src/data_layer/faiss_vector_store.py::search_similar_chunks` — tối ưu tìm kiếm hybrid (FAISS + BM25) và rerank.
- `src/application/prompt_engineering.py::build_corag_final_prompt` & `build_rag_prompt` — đảm bảo ràng buộc ngôn ngữ, anti-repetition, và cấu trúc trả lời.
- `src/data_layer/multilingual_mpnet_embeddings.py::build_embedder` — cấu hình embedder đa ngôn ngữ (nhận bàn giao từ Tiến).

## Thiện (7 chức năng — RAG, Retrieval, Rerank & Ingest strategy)

- `src/application/rag_chain_manager.py::RAGChainManager.ask` — luồng Basic RAG, tạo prompt 1-shot và thu thập contexts.
- `src/data_layer/faiss_vector_store.py::rerank_docs` — cross-encoder re-ranking và balance by source.
- `src/data_layer/faiss_vector_store.py::search_vector_only_chunks` — baseline vector-only retrieval.
- `src/application/query_rewriter.py::rewrite_query_with_history` & `is_follow_up_query` — xử lý truy vấn hội thoại + rewrite.
- `src/model_layer/ollama_inference_engine.py::_heuristic_confidence_score` (hỗ trợ đánh giá và blending điểm).
- `src/data_layer/faiss_vector_store.py::build_and_save_faiss_index` & `update_faiss_index` — xây dựng/cập nhật index FAISS (nhận bàn giao từ Tiến).
- `src/application/document_processing_pipeline.py::ingest_document` — chiến lược chunking và enrich metadata (nhận bàn giao từ Tiến).

## Hạnh (7 chức năng — UI/UX & Ingestion Flow)

- `src/presentation/streamlit_app.py::_render_chat_sidebar` — UI sidebar, nút Clear History, Clear Vector Store (UI wiring và help text).
- `src/presentation/streamlit_app.py::_append_chat` & `src/data_layer/conversation_store.py::save_persistent_history` — helper lưu chat (phần UI/UX, không core retrieval logic).
- `src/presentation/streamlit_app.py::_render_sources` — render citation / nguồn (UI phần hiển thị nguồn trích dẫn).
- `scripts/inspect_index.py` và các test helpers (`tests/test_rag_deterministic.py`) — chạy test cơ bản và script kiểm tra index.
- Hỗ trợ test UI/Smoke: chạy Streamlit smoke test và xác nhận luồng Q&A (kiểm thử nhẹ, không chỉnh sửa docs).
- `src/application/document_processing_pipeline.py::ingest_multiple_uploaded_files` — pipeline ingest nhiều file (nhận bàn giao từ Tiến).
- `src/data_layer/pdf_document_storage.py::save_uploaded_file` và `load_documents` — lưu/đọc file uploaded (nhận bàn giao từ Tiến).

Lưu ý trạng thái hiện tại: các module đều có code khung; phân công trên phản ánh các module đã tồn tại và đã được phân chia lại cho 3 thành viên sau khi loại bỏ Tiến.
��n luồng Q&A (kiểm thử nhẹ, không chỉnh sửa docs).


Lưu ý trạng thái hiện tại: các module đều có code khung; phân công trên phản ánh các module đã tồn tại. Nếu bạn muốn swap task giữa thành viên (ví dụ Thịnh thêm nhiệm vụ rerank), mình sẽ điều chỉnh nhanh theo yêu cầu.
---

## 5) Vi du trace tham so (ban moi)

### Vi du 1: Upload 2 file

Input:

- `uploaded_files = [A.docx, B.pdf]`
- `chunk_size = 1000`
- `chunk_overlap = 150`

Call chain:

1. `src/presentation/streamlit_app.py` -> `ingest_multiple_uploaded_files(...)`
2. `src/application/document_processing_pipeline.py::ingest_multiple_uploaded_files`
3. `save_uploaded_file` + `ingest_document` tren tung file
4. `load_documents` -> `load_pdf/load_docx`
5. `enrich_chunks_metadata`
6. `build_and_save_faiss_index` hoac `update_faiss_index`
7. cap nhat session_state + save_app_session

Output:

- Index moi/duoc cap nhat
- Metadata filter duoc cap nhat tren sidebar

### Vi du 2: Retrieval so sanh 3 nhanh

Input:

- query + top_k + filter

Call chain:

1. `search_similar_chunks(..., use_rerank=True)`
2. `search_similar_chunks(..., use_rerank=False)`
3. `search_vector_only_chunks(...)`

Output:

- UI co 3 tap ket qua de so sanh

### Vi du 3: Co-RAG

Input:

- `qa_query = "Tom tat 3 y chinh"`

Call chain:

1. `co_manager.ask(question=qa_query)`
2. retrieval vong 1
3. sufficiency check -> co the sinh sub_query
4. retrieval them theo vong
5. final prompt + answer
6. confidence scoring

Output:

- cau tra loi Co-RAG
- tong so vong
- sub-query tung vong
- diem tin cay x/10

---

## 6) Ket luan

- Hai tai lieu huong dan da duoc cap nhat theo kien truc moi `src/*`.
- Da bo toan bo tham chieu code cu trong `app/*`.
- Bang phan cong va luong goi ham hien phan anh dung trang thai code hien tai, gom ca cac muc da co module nhung chua noi full end-to-end.
