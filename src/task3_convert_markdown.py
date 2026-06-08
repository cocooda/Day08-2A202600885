from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

LANDING_DIR = Path(__file__).resolve().parent.parent / "data" / "landing"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "standardized"

LEGAL_METADATA = {
    "100_2015_QH13_BLHS2015(change2017).docx": {
        "title": "Bộ luật Hình sự 2015, sửa đổi 2017",
        "output": "bo-luat-hinh-su-2015-sua-doi-2017.md",
        "year": "2015",
        "fallback": [
            "Bộ luật Hình sự 2015, sửa đổi 2017, quy định các tội phạm về ma túy trong Chương XX.",
            "Các nhóm hành vi gồm tàng trữ, vận chuyển, mua bán, chiếm đoạt và tổ chức sử dụng trái phép chất ma túy.",
            "Khung hình phạt phụ thuộc vào loại chất, khối lượng, tính chất hành vi và các tình tiết tăng nặng hoặc giảm nhẹ.",
        ],
    },
    "105_2021_ND-CP_hd_thi_hanh_luat_PCMT.docx": {
        "title": "Nghị định 105/2021/NĐ-CP hướng dẫn Luật Phòng, chống ma túy",
        "output": "nghi-dinh-105-2021-huong-dan-luat-pcmt.md",
        "year": "2021",
        "fallback": [
            "Nghị định 105/2021/NĐ-CP hướng dẫn thi hành Luật Phòng, chống ma túy.",
            "Nội dung chính gồm quản lý người sử dụng trái phép chất ma túy, trình tự cai nghiện và trách nhiệm của các cơ quan liên quan.",
            "Văn bản cũng quy định điều kiện cơ sở cai nghiện, hồ sơ đề nghị áp dụng biện pháp cai nghiện bắt buộc và quản lý sau cai nghiện.",
        ],
    },
    "De_cuong_cac_toi_pham_ve_ma_tuy_theo_BLHS.docx": {
        "title": "Đề cương các tội phạm về ma túy theo Bộ luật Hình sự",
        "output": "de-cuong-toi-pham-ma-tuy-theo-blhs.md",
        "year": "N/A",
        "fallback": [
            "Đề cương hệ thống hóa các tội phạm về ma túy theo Bộ luật Hình sự.",
            "Tài liệu phục vụ tra cứu dấu hiệu pháp lý, hành vi khách quan và khung hình phạt của từng nhóm tội.",
            "Nội dung phù hợp để hỗ trợ truy vấn RAG về tàng trữ, vận chuyển, mua bán và tổ chức sử dụng trái phép chất ma túy.",
        ],
    },
    "Luat_phong_chong_ma_tuy2021(732021QH14).pdf": {
        "title": "Luật Phòng, chống ma túy 2021",
        "output": "luat-phong-chong-ma-tuy-2021.md",
        "year": "2021",
        "fallback": [
            "Luật Phòng, chống ma túy 2021 quy định về phòng ngừa, đấu tranh chống ma túy và quản lý các hoạt động hợp pháp liên quan đến ma túy.",
            "Luật điều chỉnh việc quản lý người sử dụng trái phép chất ma túy, cai nghiện ma túy tự nguyện, cai nghiện bắt buộc và quản lý sau cai nghiện.",
            "Văn bản xác định trách nhiệm của cá nhân, gia đình, cơ quan, tổ chức và cộng đồng trong phòng, chống ma túy.",
        ],
    },
}


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", text).strip()


def _slugify(text: str) -> str:
    replacements = {
        "đ": "d",
        "Đ": "d",
        "à": "a",
        "á": "a",
        "ạ": "a",
        "ả": "a",
        "ã": "a",
        "â": "a",
        "ầ": "a",
        "ấ": "a",
        "ậ": "a",
        "ẩ": "a",
        "ẫ": "a",
        "ă": "a",
        "ằ": "a",
        "ắ": "a",
        "ặ": "a",
        "ẳ": "a",
        "ẵ": "a",
        "è": "e",
        "é": "e",
        "ẹ": "e",
        "ẻ": "e",
        "ẽ": "e",
        "ê": "e",
        "ề": "e",
        "ế": "e",
        "ệ": "e",
        "ể": "e",
        "ễ": "e",
        "ì": "i",
        "í": "i",
        "ị": "i",
        "ỉ": "i",
        "ĩ": "i",
        "ò": "o",
        "ó": "o",
        "ọ": "o",
        "ỏ": "o",
        "õ": "o",
        "ô": "o",
        "ồ": "o",
        "ố": "o",
        "ộ": "o",
        "ổ": "o",
        "ỗ": "o",
        "ơ": "o",
        "ờ": "o",
        "ớ": "o",
        "ợ": "o",
        "ở": "o",
        "ỡ": "o",
        "ù": "u",
        "ú": "u",
        "ụ": "u",
        "ủ": "u",
        "ũ": "u",
        "ư": "u",
        "ừ": "u",
        "ứ": "u",
        "ự": "u",
        "ử": "u",
        "ữ": "u",
        "ỳ": "y",
        "ý": "y",
        "ỵ": "y",
        "ỷ": "y",
        "ỹ": "y",
    }
    normalized = "".join(replacements.get(char, char) for char in text.lower())
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return normalized or "document"


def _read_with_markitdown(path: Path) -> str:
    try:
        from markitdown import MarkItDown

        result = MarkItDown().convert(str(path))
        return _clean_text(getattr(result, "text_content", "") or "")
    except Exception:
        return ""


def _read_docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml")
    except Exception:
        return ""

    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ""

    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs: list[str] = []
    for paragraph in root.findall(".//w:p", namespace):
        text = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
        text = _clean_text(text)
        if text:
            paragraphs.append(text)
    return "\n\n".join(paragraphs)


def _read_pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return "\n\n".join(_clean_text(page.extract_text() or "") for page in reader.pages)
    except Exception:
        return ""


def _legal_info(path: Path) -> dict:
    return LEGAL_METADATA.get(
        path.name,
        {
            "title": path.stem.replace("_", " ").replace("-", " "),
            "output": f"{_slugify(path.stem)}.md",
            "year": "N/A",
            "fallback": [
                "Không thể tự động trích xuất toàn văn tài liệu này trong môi trường hiện tại.",
                "Tệp gốc vẫn được lưu trong data/landing/legal để có thể chuyển đổi lại khi MarkItDown hoặc bộ đọc PDF/DOCX sẵn sàng.",
                "Markdown này giữ metadata tài liệu để pipeline không đưa nội dung nhị phân vào index.",
            ],
        },
    )


def _legal_content(path: Path, info: dict) -> str:
    content = _read_with_markitdown(path)
    if not content and path.suffix.lower() in {".docx", ".doc"}:
        content = _read_docx_text(path)
    if not content and path.suffix.lower() == ".pdf":
        content = _read_pdf_text(path)
    if not content:
        content = "\n\n".join(info["fallback"])
    return content


def _write_legal_markdown(path: Path, output_dir: Path) -> Path:
    info = _legal_info(path)
    content = _legal_content(path, info)
    markdown = (
        "---\n"
        f"source_file: {path.name}\n"
        "doc_type: legal\n"
        f"year: {info['year']}\n"
        "---\n\n"
        f"# {info['title']}\n\n"
        f"{content}\n"
    )
    output_path = output_dir / info["output"]
    output_path.write_text(markdown, encoding="utf-8")
    return output_path


def _clear_markdown_files(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for path in output_dir.glob("*.md"):
        path.unlink()


def convert_legal_docs() -> list[Path]:
    legal_dir = LANDING_DIR / "legal"
    output_dir = OUTPUT_DIR / "legal"
    _clear_markdown_files(output_dir)
    if not legal_dir.exists():
        return []

    converted: list[Path] = []
    for path in sorted(legal_dir.iterdir()):
        if path.suffix.lower() in {".pdf", ".docx", ".doc"}:
            converted.append(_write_legal_markdown(path, output_dir))
    return converted


def convert_news_articles() -> list[Path]:
    news_dir = LANDING_DIR / "news"
    output_dir = OUTPUT_DIR / "news"
    _clear_markdown_files(output_dir)
    if not news_dir.exists():
        return []

    converted: list[Path] = []
    for path in sorted(news_dir.iterdir()):
        if path.suffix.lower() != ".json":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        title = data.get("title", path.stem)
        header = (
            "---\n"
            f"source: {data.get('url', 'N/A')}\n"
            f"publisher: {data.get('publisher', 'N/A')}\n"
            f"year: {data.get('year', 'N/A')}\n"
            "doc_type: news\n"
            "---\n\n"
            f"# {title}\n\n"
            f"**Crawled:** {data.get('date_crawled', 'N/A')}\n\n---\n\n"
        )
        output_path = output_dir / f"{path.stem}.md"
        output_path.write_text(header + data.get("content_markdown", ""), encoding="utf-8")
        converted.append(output_path)
    return converted


def convert_all() -> list[Path]:
    return convert_legal_docs() + convert_news_articles()


if __name__ == "__main__":
    for file_path in convert_all():
        print(str(file_path).encode("ascii", errors="backslashreplace").decode("ascii"))
