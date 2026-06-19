"""PDF/DOCX/TXT/MD/PPTX document loading, saving, and raw text extraction."""
from __future__ import annotations

import io
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, List

from docx import Document as DocxDocument
from langchain_community.document_loaders import PDFPlumberLoader
from langchain_core.documents import Document
from PIL import Image

from src.config import RAW_DIR
from src.utils import sanitize_name, source_name_from_path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def split_stuck_vietnamese_words(text: str) -> str:
    """
    Fixed heuristic to split only specific impossible combinations in Vietnamese PDFs.
    """
    # Fix 'thủcông', 'ngữcảnh', 'sốcăn', 'bổsung', 'tổhợp'
    replacements = {
        'ủc': 'ủ c', 'ữc': 'ữ c', 'ịnhh': 'ịnh h', 'ựcư': 'ực ư', 
        'ạnhm': 'ạnh m', 'ốcă': 'ố că', 'ổsu': 'ổ su', 'ổhợ': 'ổ hợ'
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def _join_spans_with_spacing(spans: list[dict]) -> str:
    parts: list[str] = []
    prev: dict | None = None
    for span in spans:
        text = span.get("text", "")
        if not text:
            continue
        if prev is not None:
            prev_bbox = prev.get("bbox")
            curr_bbox = span.get("bbox")
            if prev_bbox and curr_bbox:
                gap = curr_bbox[0] - prev_bbox[2]
                size = min(prev.get("size", 10.0), span.get("size", 10.0))
                threshold = max(1.0, size * 0.2)
                if gap > threshold and parts and not parts[-1].endswith(" "):
                    parts.append(" ")
            else:
                if parts and parts[-1] and parts[-1][-1].isalnum() and text[0].isalnum():
                    parts.append(" ")
        parts.append(text)
        prev = span
    return "".join(parts)


def _join_chars_with_spacing(chars: list[dict], gap_ratio: float, min_gap: float) -> str:
    parts: list[str] = []
    prev: dict | None = None
    for ch in chars:
        text = ch.get("c", "")
        if not text:
            continue
        if prev is not None:
            prev_bbox = prev.get("bbox")
            curr_bbox = ch.get("bbox")
            if prev_bbox and curr_bbox:
                gap = curr_bbox[0] - prev_bbox[2]
                size = min(prev.get("size", 10.0), ch.get("size", 10.0))
                if size <= 0:
                    size = max(1.0, prev_bbox[3] - prev_bbox[1])
                threshold = max(min_gap, size * gap_ratio) # gap_ratio là tỉ lệ với kích thước font, min_gap là khoảng cách tối thiểu, threshold là khoảng cách tối thiểu để thêm khoảng trắng
                if gap > threshold and parts and not parts[-1].endswith(" "): 
                    parts.append(" ")
            else:
                if parts and parts[-1] and parts[-1][-1].isalnum() and text[0].isalnum():
                    parts.append(" ")
        parts.append(text)
        prev = ch
    return "".join(parts)


def _extract_line_text_rawdict(line: dict, gap_ratio: float, min_gap: float) -> str:
    chars: list[dict] = []
    for span in line.get("spans", []):
        span_size = span.get("size", 10.0) 
        for ch in span.get("chars", []):
            if ch.get("c"):
                chars.append({"c": ch.get("c"), "bbox": ch.get("bbox"), "size": span_size})

    if not chars:
        return ""
    chars.sort(key=lambda item: item["bbox"][0] if item.get("bbox") else 0)
    return _join_chars_with_spacing(chars, gap_ratio, min_gap).strip()


def _extract_block_text_rawdict(block: dict, gap_ratio: float, min_gap: float) -> str:
    lines: list[str] = []
    for line in block.get("lines", []):
        line_text = _extract_line_text_rawdict(line, gap_ratio, min_gap)
        if line_text:
            lines.append(line_text)
    return "\n".join(lines)


def _score_extracted_text(text: str) -> float:
    if not text:
        return 1e9
    lines = [line.strip() for line in text.splitlines()]
    non_empty_lines = [line for line in lines if line]
    newline_ratio = text.count("\n") / max(1, len(text))

    short_lines = [line for line in non_empty_lines if len(line.split()) <= 3]
    short_line_ratio = len(short_lines) / max(1, len(non_empty_lines))

    tokens = re.findall(r"\S+", text)
    long_tokens = [token for token in tokens if len(token) >= 20]
    long_token_ratio = len(long_tokens) / max(1, len(tokens))

    camel_hits = len(re.findall(r"[a-zà-ỹ][A-ZÀ-Ỹ]", text))
    camel_ratio = camel_hits / max(1, len(text))

    return (2.0 * short_line_ratio) + (1.5 * newline_ratio) + (2.5 * long_token_ratio) + (3.0 * camel_ratio)


def _extract_pdfplumber_text(path: str | Path) -> tuple[str, list[Document]]:
    docs: list[Document] = []
    parts: list[str] = []
    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text(
                    layout=True,
                    x_tolerance=2, # x_tolerance khoảng cách tối đa giữa các ký tự trong 1 hàng để coi là cùng 1 hàng
                    y_tolerance=2, # y_tolerance khoảng cách tối đa giữa các ký tự trong 1 cột để coi là cùng 1 cột
                )
                if text:
                    cleaned = text.strip().replace("</div>", "").replace("<div>", "")
                    if cleaned:
                        parts.append(cleaned)
                        docs.append(Document(page_content=cleaned, metadata={"source": str(path), "page": page_num}))
        return "\n\n".join(parts).strip(), docs
    except Exception:
        return "", []


# ---------------------------------------------------------------------------
# Document loading
# ---------------------------------------------------------------------------

def load_pdf_advanced(path: str | Path) -> List[Document]:
    """Advanced PDF loader with smart column sorting and OCR."""
    try:
        import fitz
        import pytesseract                                                                                                                                                                                                                                                                                              # type: ignore
        import platform
        if platform.system() == "Windows":
            pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        tessdata_dir = str(Path(__file__).resolve().parent.parent.parent / "tessdata")
        if os.path.exists(tessdata_dir):
            os.environ["TESSDATA_PREFIX"] = tessdata_dir

        documents = []
        pages_with_columns = 0
        abnormal_pages = 0
        prefer_column_first = False

        with fitz.open(str(path)) as pdf:
            for page_num, page in enumerate(pdf, start=1):
                page_width = page.rect.width
                page_height = page.rect.height
                mid_x = page_width / 2

                row_pair_threshold = 0.4
                interleave_fallback_threshold = 0.55
                row_min_interleave_threshold = 0.15
                row_y_tolerance = max(6.0, page_height * 0.012)

                def get_block_group(b):
                    x0, y0, x1, y1 = b[:4]
                    # Titles/Full-width headers
                    if (x1 - x0) > page_width * 0.65:
                        return 0
                    # Left column
                    if x1 <= mid_x + 15:
                        return 1
                    # Right column
                    if x0 >= mid_x - 15:
                        return 2
                    return 0

                char_gap_ratio = 0.25
                char_min_gap = 1.0

                # Sử dụng rawdict để lấy từng ký tự cho spacing chính xác hơn
                page_dict = page.get_text("rawdict")
                page_elements = []

                for block in page_dict["blocks"]: 
                    bbox = block["bbox"] # (x0, y0, x1, y1)
                    group = get_block_group(bbox)

                    if block["type"] == 0: # Khối văn bản
                        # Ghép các dòng trong block
                        block_text = _extract_block_text_rawdict(block, char_gap_ratio, char_min_gap)

                        content = block_text.strip()
                        if content:
                            content = split_stuck_vietnamese_words(content)
                            page_elements.append({
                                "y0": bbox[1], "y1": bbox[3], "x": bbox[0], "x1": bbox[2],
                                "group": group, "content": content
                            })

                    elif block["type"] == 1: # Khối hình ảnh
                        try:
                            image_bytes = block["image"]
                            if image_bytes and len(image_bytes) > 500:
                                img = Image.open(io.BytesIO(image_bytes))
                                ocr_res = pytesseract.image_to_string(img, lang="vie").strip()
                                if ocr_res and len(ocr_res) >= 3:
                                    page_elements.append({
                                        "y0": bbox[1], "y1": bbox[3], "x": bbox[0], "x1": bbox[2],
                                        "group": group,
                                        "content": f"\n[Nội dung từ ảnh]:\n{ocr_res}"
                                    })
                        except: pass

                # --- QUÉT ẢNH DỰ PHÒNG (BACKUP SCAN) ---
                try:
                    img_list = page.get_images(full=True)
                    for img_info in img_list:
                        xref = img_info[0]
                        base_image = pdf.extract_image(xref)
                        image_bytes = base_image["image"]
                        if len(image_bytes) > 1000:
                            img = Image.open(io.BytesIO(image_bytes))
                            ocr_res = pytesseract.image_to_string(img, lang="vie").strip()
                            if ocr_res and len(ocr_res) >= 3:
                                page_elements.append({
                                    "y0": page_height / 2, "y1": page_height / 2 + 5, 
                                    "x": 0, "x1": page_width, "group": 0,
                                    "content": f"\n[Nội dung bổ sung từ ảnh UI]:\n{ocr_res}"
                                })
                except: pass

                # Nếu trang trống trơn (có thể là trang scan hoàn toàn)
                if not page_elements:
                    try:
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples) 
                        full_page_ocr = pytesseract.image_to_string(img, lang="vie").strip()
                        if len(full_page_ocr) >= 10:
                            page_elements.append({
                                "y0": 0, "y1": page_height, "x": 0, "x1": page_width, "group": 0,
                                "content": f"\n[Nội dung quét toàn trang]:\n{full_page_ocr}"
                            })
                    except: pass

                # Lúc này page_elements sẽ như thế này 
                # page_elements = [
                #     # Từ rawdict text blocks (type==0):
                #     {"y0": 30,  "y1": 45,  "x": 50,  "x1": 290, "group": 0, "content": "I. GIỚI THIỆU"},
                #     {"y0": 50,  "y1": 200, "x": 50,  "x1": 280, "group": 1, "content": "Đây là đoạn cột trái..."},
                #     {"y0": 50,  "y1": 150, "x": 310, "x1": 550, "group": 2, "content": "Đây là đoạn cột phải..."},
                #     {"y0": 210, "y1": 350, "x": 50,  "x1": 280, "group": 1, "content": "Tiếp tục cột trái..."},
                #     # Từ OCR ảnh (type==1 hoặc backup scan):
                #     {"y0": 400, "y1": 500, "x": 100, "x1": 450, "group": 0, "content": "[Nội dung từ ảnh]:\nBiểu đồ..."},
                # ]


                # --- THUẬT TOÁN SẮP XẾP THEO VÙNG (REGIONAL COLUMN SORTING) ---
                # Sắp xếp tất cả theo Y để xử lý từ trên xuống dưới
                page_elements.sort(key=lambda e: e["y0"])

                # vd: sau khi page_elements đã sort Y:                                   final_page_elements:
                # [y=30,  group=0, "I. GIỚI THIỆU"]                                   [y=30,  group=0, "I. GIỚI THIỆU"]   
                # [y=50,  group=1, "Cột trái 1"]                                      [y=50,  group=1, "Cột trái 1"]     
                # [y=50,  group=2, "Cột phải 1"]                                      [y=210, group=1, "Cột trái 2"]
                # [y=210, group=1, "Cột trái 2"]                                      [y=50,  group=2, "Cột phải 1"]
                # [y=400, group=0, "II. KẾT LUẬN"]                                    [y=400, group=0, "II. KẾT LUẬN"]  

                left_blocks = [e for e in page_elements if e["group"] == 1]
                right_blocks = [e for e in page_elements if e["group"] == 2]
                top_fullwidth = any(
                    e["group"] == 0 and e["y0"] <= page_height * 0.22
                    for e in page_elements
                )
                gutter_ratio = 0.0
                if left_blocks and right_blocks:
                    left_max_x1 = max(e.get("x1", e["x"]) for e in left_blocks)
                    right_min_x0 = min(e["x"] for e in right_blocks)
                    gutter_ratio = (right_min_x0 - left_max_x1) / max(1.0, page_width) #Tính tỉ lệ khoảng cách giữa cột trái và cột phải so với chiều rộng trang

                column_separated = gutter_ratio >= 0.04 
                if (top_fullwidth or column_separated) and left_blocks and right_blocks:
                    if len(left_blocks) >= 3 and len(right_blocks) >= 3:
                        prefer_column_first = True

                def compute_row_pair_ratio(left, right) -> float:
                    if not left or not right:
                        return 0.0
                    pairs = 0
                    used_right = set()
                    for l in left:
                        l_height = max(1.0, l["y1"] - l["y0"])
                        for idx, r in enumerate(right):
                            if idx in used_right:
                                continue
                            r_height = max(1.0, r["y1"] - r["y0"])
                            overlap = min(l["y1"], r["y1"]) - max(l["y0"], r["y0"])
                            if overlap >= 0.4 * min(l_height, r_height) or abs(l["y0"] - r["y0"]) <= row_y_tolerance:
                                pairs += 1
                                used_right.add(idx)
                                break
                    return pairs / max(1, min(len(left), len(right)))

                def compute_interleave_ratio(elements) -> float:
                    groups = [e["group"] for e in elements if e["group"] in (1, 2)]
                    if len(groups) < 2:
                        return 0.0
                    switches = sum(1 for i in range(1, len(groups)) if groups[i] != groups[i - 1])
                    return switches / (len(groups) - 1)

                row_pair_ratio = compute_row_pair_ratio(left_blocks, right_blocks)
                # Ưu tiên Column mode cho academic papers trừ khi nó thực sự giống 1 cái bảng
                layout_mode = "column" 
                if row_pair_ratio >= 0.85: # Chỉ dùng Row mode nếu cực kỳ giống bảng (85% khớp hàng)
                    layout_mode = "row"
                
                # Nếu có đủ dữ kiện của 1 trang 2 cột, ép buộc dùng Column mode
                if left_blocks and right_blocks:
                    if len(left_blocks) >= 2 and len(right_blocks) >= 2:
                        layout_mode = "column"

                if layout_mode == "row":
                    final_page_elements = sorted(page_elements, key=lambda e: (e["y0"], e["x"]))
                else:
                    final_page_elements = []
                    temp_column_elements = []

                    for el in page_elements:
                        if el["group"] == 0:
                            # Nếu gặp Group 0 (Toàn khổ), ta phải "xả" hết các cột đang chờ
                            if temp_column_elements:
                                # Sắp xếp các cột đang chờ: Nhóm 1 (Trái) trước, rồi đến Nhóm 2 (Phải)
                                temp_column_elements.sort(key=lambda x: (x["group"], x["y0"]))
                                final_page_elements.extend(temp_column_elements)
                                temp_column_elements = []
                            final_page_elements.append(el)
                        else:
                            # Gom các khối cột lại để xử lý sau
                            temp_column_elements.append(el)

                    # Xả nốt các khối cột còn lại ở cuối trang
                    if temp_column_elements:
                        temp_column_elements.sort(key=lambda x: (x["group"], x["y0"]))
                        final_page_elements.extend(temp_column_elements)

                    # vd: sau khi sắp xếp final_page_elements:
                    # final_page_elements:
                    # [y=30,  group=0, "I. GIỚI THIỆU"]           
                    # [y=50,  group=1, "Cột trái 1"]              
                    # [y=210, group=1, "Cột trái 2"]             
                    # [y=50,  group=2, "Cột phải 1"]             
                    # [y=400, group=0, "II. KẾT LUẬN"]           

                if left_blocks and right_blocks:
                    pages_with_columns += 1
                    interleave_ratio = compute_interleave_ratio(final_page_elements)
                    if layout_mode == "column" and interleave_ratio >= interleave_fallback_threshold:
                        abnormal_pages += 1
                    elif layout_mode == "row" and row_pair_ratio >= row_pair_threshold and interleave_ratio <= row_min_interleave_threshold:
                        abnormal_pages += 1

                page_text = "\n\n".join([el["content"] for el in final_page_elements]).strip()
                documents.append(Document(
                    page_content=page_text, 
                    metadata={"source": str(path), "file_type": "pdf", "page": page_num}
                ))

        # Phân tích tổng thể để quyết định có dùng Plumber làm fallback không
        all_pymupdf_text = "\n\n".join([d.page_content for d in documents]).strip()
        raw_text_pymupdf = all_pymupdf_text.replace("</div>", "").replace("<div>", "")
        
        plumber_text, _ = _extract_pdfplumber_text(path)

        # QUYẾT ĐỊNH CHỌN BỘ TRÍCH XUẤT (EXTRACTION SELECTION)
        # ÉP BUỘC dùng PyMuPDF vì nó có bộ Regional Sorting cực tốt cho báo cáo 2 cột.
        # Chỉ dùng Plumber nếu PyMuPDF hoàn toàn không ra chữ.
        use_plumber = False
        if not raw_text_pymupdf and plumber_text:
            use_plumber = True
        
        # Quay lại cơ chế Document theo từng trang nhưng bổ sung Overlap thủ công
        final_documents: list[Document] = []
        overlap_size = 300 # Số ký tự overlap giữa các trang
        prev_page_tail = ""

        for doc in documents:
            page_content = doc.page_content.strip()
            # Làm sạch text
            page_content = re.sub(r'(?<!\n)\n(?!\n)', ' ', page_content)
            
            # Đắp phần đuôi của trang trước vào đầu trang sau để tạo overlap
            current_page_text = f"... {prev_page_tail}\n\n{page_content}" if prev_page_tail else page_content
            
            final_documents.append(Document(
                page_content=current_page_text,
                metadata={
                    "source": str(path),
                    "file_type": "pdf",
                    "page": doc.metadata["page"],
                    "extraction_method": "fitz_regional_advanced"
                }
            ))
            
            # Lưu lại phần đuôi của trang hiện tại cho trang kế tiếp
            prev_page_tail = page_content[-overlap_size:] if len(page_content) > overlap_size else page_content

        return final_documents
    except Exception as e:
        print(f"⚠️ PDF Advanced failed: {e}")
        return load_pdf(path)


def load_docx(path: str | Path) -> List[Document]:
    """Context-aware DOCX loader."""
    try:
        doc = DocxDocument(str(path))
        import pytesseract                                                                                                                                                                                  # type: ignore
        import platform
        if platform.system() == "Windows":
            pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        tessdata_dir = str(Path(__file__).resolve().parent.parent.parent / "tessdata")
        if os.path.exists(tessdata_dir):
            os.environ["TESSDATA_PREFIX"] = tessdata_dir
        full_content_parts = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if text:
                full_content_parts.append(text)
            
            for run in paragraph.runs:
                if 'drawing' in run.element.xml:
                    try:
                        blip_ids = re.findall(r'r:embed="([^"]+)"', run.element.xml)
                        for rId in blip_ids:
                            if rId not in doc.part.related_parts:
                                continue
                            image_part = doc.part.related_parts[rId] 
                            img = Image.open(io.BytesIO(image_part.blob))
                            ocr_res = pytesseract.image_to_string(img, lang="vie").strip()
                            if ocr_res and len(ocr_res) >= 5:
                                full_content_parts.append(f"\n[Nội dung hình ảnh]:\n{ocr_res}\n")
                            elif ocr_res:
                                full_content_parts.append(f"\n[Nội dung hình ảnh]:\n{ocr_res}\n")
                    except FileNotFoundError:
                        import logging
                        logging.getLogger(__name__).error("Tesseract not found")
                    except Exception as e:
                        import logging
                        logging.getLogger(__name__).warning(f"OCR failed: {e}")

        # --- PHƯƠNG PHÁP 2: TÌM ẢNH TỪ RELATIONSHIPS (header, footer, textbox) ---
        try:
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        image_part = rel.target_part
                        if hasattr(image_part, 'blob') and len(image_part.blob) > 500:
                            img = Image.open(io.BytesIO(image_part.blob))
                            ocr_res = pytesseract.image_to_string(img, lang="vie").strip()
                            if ocr_res and len(ocr_res) >= 5:
                                full_content_parts.append(f"\n[Nội dung hình ảnh]:\n{ocr_res}\n")
                    except:
                        pass
        except:
            pass

        # --- QUÉT BẢNG BIỂU WORD ---
        for table in doc.tables:
            for row in table.rows:
                row_data = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_data:
                    full_content_parts.append(" | ".join(row_data))

        all_text = "\n".join(full_content_parts).strip()
        # No splitting logic for Word as it is usually clean
        return [Document(page_content=all_text, metadata={"source": str(path), "file_type": "docx"})]
    except Exception as e:
        print(f"⚠️ load_docx failed: {e}")
        doc = DocxDocument(str(path))
        return [Document(page_content="\n".join([p.text for p in doc.paragraphs]), metadata={"source": str(path)})]


def load_pdf(path: str | Path) -> List[Document]:
    """Fallback loader."""
    _, docs = _extract_pdfplumber_text(path)
    return docs

def load_txt(path: str | Path) -> List[Document]:
    """Load plain text (.txt) file."""
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={"source": str(file_path), "file_type": "txt"})]
    except Exception as e:
        print(f"⚠️ load_txt failed: {e}")
        return []


def load_md(path: str | Path) -> List[Document]:
    """Load Markdown (.md) file, returning plain text (markdown syntax preserved)."""
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            return []
        return [Document(page_content=text, metadata={"source": str(file_path), "file_type": "md"})]
    except Exception as e:
        print(f"⚠️ load_md failed: {e}")
        return []


def load_pptx(path: str | Path) -> List[Document]:
    """Load PowerPoint (.pptx) file.

    Strategy:
    - Extract text from every slide (shapes, tables, notes).
    - If the file has many slides, group them into overlapping windows
      (SLIDE_WINDOW slides each, with SLIDE_STEP step) so each Document
      carries enough context for the LLM.
    - If the file is short (few slides or little text), keep one Document per slide.
    """
    SLIDE_WINDOW = 3   # slides per document window
    SLIDE_STEP   = 2   # step between windows (overlap = SLIDE_WINDOW - SLIDE_STEP)
    MIN_CHARS_FOR_WINDOWING = 300  # total chars threshold to trigger windowing

    file_path = Path(path)
    try:
        from pptx import Presentation  # python-pptx
        prs = Presentation(str(file_path))

        # --- Pass 1: Extract text per slide ---
        slide_texts: list[tuple[int, str]] = []  # (slide_num, text)
        for slide_num, slide in enumerate(prs.slides, start=1):
            parts: list[str] = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        line = "".join(run.text for run in para.runs).strip()
                        if line:
                            parts.append(line)
                if shape.has_table:
                    for row in shape.table.rows:
                        row_texts = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_texts:
                            parts.append(" | ".join(row_texts))
            if slide.has_notes_slide:
                notes_frame = slide.notes_slide.notes_text_frame
                if notes_frame:
                    notes_text = notes_frame.text.strip()
                    if notes_text:
                        parts.append(f"[Ghi chú slide {slide_num}]: {notes_text}")
            slide_text = "\n".join(parts).strip()
            if slide_text:
                slide_texts.append((slide_num, slide_text))

        if not slide_texts:
            return []

        total_chars = sum(len(t) for _, t in slide_texts)
        n_slides = len(slide_texts)

        # --- Pass 2: Decide grouping strategy ---
        # For small files or very few slides, keep one Document per slide
        if n_slides <= SLIDE_WINDOW or total_chars < MIN_CHARS_FOR_WINDOWING:
            return [
                Document(
                    page_content=f"[Slide {snum}]\n{stext}",
                    metadata={"source": str(file_path), "file_type": "pptx",
                              "page": snum, "slide_start": snum, "slide_end": snum}
                )
                for snum, stext in slide_texts
            ]

        # For larger files: sliding-window grouping
        documents: List[Document] = []
        i = 0
        while i < n_slides:
            window = slide_texts[i: i + SLIDE_WINDOW]
            start_slide = window[0][0]
            end_slide   = window[-1][0]
            combined_parts: list[str] = []
            for snum, stext in window:
                combined_parts.append(f"[Slide {snum}]\n{stext}")
            combined_text = "\n\n".join(combined_parts).strip()
            if combined_text:
                documents.append(Document(
                    page_content=combined_text,
                    metadata={
                        "source": str(file_path),
                        "file_type": "pptx",
                        "page": start_slide,          # for backward-compat display
                        "slide_start": start_slide,
                        "slide_end": end_slide,
                    }
                ))
            i += SLIDE_STEP

        return documents
    except Exception as e:
        print(f"⚠️ load_pptx failed: {e}")
        return []


def load_documents(path: str | Path, use_advanced_pdf: bool = False) -> List[Document]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return load_pdf_advanced(file_path) if use_advanced_pdf else load_pdf(file_path)
    if suffix == ".docx":
        return load_docx(file_path)
    if suffix == ".txt":
        return load_txt(file_path)
    if suffix == ".md":
        return load_md(file_path)
    if suffix == ".pptx":
        return load_pptx(file_path)
    raise ValueError(f"Unsupported: {suffix}")

def save_uploaded_file(uploaded_file: Any, target_dir: Path = RAW_DIR) -> Path:
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / uploaded_file.name
    file_path.write_bytes(uploaded_file.getbuffer())
    return file_path

def enrich_chunks_metadata(chunks: list[Document], file_path: Path) -> list[Document]:
    source = str(file_path)
    for doc in chunks:
        m = dict(doc.metadata or {})
        m.setdefault("source", source)
        m["file_name"] = file_path.name
        m["file_type"] = file_path.suffix.lower().lstrip(".")
        m["upload_time"] = datetime.now().isoformat(timespec="seconds")
        m["upload_date"] = m["upload_time"][:10]
        doc.metadata = m
    return chunks
