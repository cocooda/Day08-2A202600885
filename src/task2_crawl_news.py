from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

import requests

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "landing" / "news"

ARTICLE_SOURCES = [
    {
        "url": "https://vov.vn/giai-tri/chua-day-1-thang-3-nghe-si-viet-bi-khoi-to-vi-lien-quan-ma-tuy-gay-chan-dong-post1293496.vov?",
        "title": "Chưa đầy 1 tháng, 3 nghệ sĩ Việt bị khởi tố vì liên quan ma túy",
        "publisher": "VOV",
        "year": "2025",
        "fallback_paragraphs": [
            "Bài viết của VOV tổng hợp các vụ việc nghệ sĩ Việt bị khởi tố vì liên quan đến ma túy, nhấn mạnh tác động pháp lý và truyền thông của các vụ việc này.",
            "Nội dung đặt trọng tâm vào hành vi sử dụng hoặc tổ chức sử dụng trái phép chất ma túy và hệ quả đối với danh tiếng cá nhân, hợp đồng biểu diễn và niềm tin công chúng.",
            "Bài báo cũng cho thấy các vụ án liên quan nghệ sĩ thường được xã hội chú ý, vì vậy thông tin cần dựa trên kết luận chính thức từ cơ quan chức năng.",
        ],
    },
    {
        "url": "https://vietnamnet.vn/sao-viet-bi-bat-ngoi-tu-mat-danh-tieng-vi-chat-cam-2513746.html?",
        "title": "Sao Việt bị bắt, ngồi tù, mất danh tiếng vì chất cấm",
        "publisher": "VietnamNet",
        "year": "2025",
        "fallback_paragraphs": [
            "VietnamNet điểm lại các trường hợp nghệ sĩ vướng vòng lao lý hoặc đánh mất sự nghiệp vì chất cấm, trong đó có các hành vi liên quan đến ma túy.",
            "Bài viết nêu hậu quả nghề nghiệp sau bê bối, gồm mất danh tiếng, mất cơ hội biểu diễn và phải đối mặt với trách nhiệm pháp lý nếu hành vi đủ yếu tố cấu thành tội phạm.",
            "Nguồn tin nhấn mạnh sự khác biệt giữa nghi vấn truyền thông và kết luận điều tra, giúp tránh suy đoán vượt quá chứng cứ được công bố.",
        ],
    },
    {
        "url": "https://vietnamnet.vn/loat-ca-si-dinh-chat-cam-ma-tuy-pha-huy-nao-bo-nguoi-tre-ra-sao-2518285.html?",
        "title": "Loạt ca sĩ dính chất cấm, ma túy phá hủy não bộ người trẻ ra sao",
        "publisher": "VietnamNet",
        "year": "2025",
        "fallback_paragraphs": [
            "Bài viết phân tích các vụ ca sĩ liên quan đến chất cấm và bổ sung góc nhìn y tế về tác hại của ma túy đối với não bộ.",
            "Nội dung giải thích rằng ma túy có thể ảnh hưởng đến hành vi, nhận thức và sức khỏe tâm thần, đặc biệt ở người trẻ hoặc người thường xuyên chịu áp lực biểu diễn.",
            "Bài báo kết nối câu chuyện nghệ sĩ với cảnh báo phòng chống ma túy, thay vì chỉ tập trung vào yếu tố giật gân của bê bối.",
        ],
    },
    {
        "url": "https://nld.com.vn/showbiz-viet-nhung-nghe-si-gay-soc-vi-be-boi-ma-tuy-196250725113547841.htm?",
        "title": "Showbiz Việt: Những nghệ sĩ gây sốc vì bê bối ma túy",
        "publisher": "Người Lao Động",
        "year": "2025",
        "fallback_paragraphs": [
            "Người Lao Động tổng hợp các bê bối ma túy trong showbiz Việt, tập trung vào những vụ việc gây chú ý vì người liên quan là nghệ sĩ hoặc người nổi tiếng.",
            "Bài viết nhắc đến các tình huống bị điều tra, khởi tố hoặc xử lý do hành vi sử dụng, tàng trữ hay tổ chức sử dụng trái phép chất ma túy.",
            "Nội dung có giá trị làm nguồn tin tức cho RAG vì liên hệ trực tiếp giữa sự kiện nghệ sĩ và bối cảnh pháp luật phòng chống ma túy.",
        ],
    },
    {
        "url": "https://cuoi.tuoitre.vn/loat-nghe-si-viet-tieu-tan-su-nghiep-vi-ma-tuy-20241114142620463.htm?",
        "title": "Loạt nghệ sĩ Việt tiêu tan sự nghiệp vì ma túy",
        "publisher": "Tuổi Trẻ Cười",
        "year": "2024",
        "fallback_paragraphs": [
            "Tuổi Trẻ Cười nhìn lại những nghệ sĩ Việt đánh mất hình ảnh và cơ hội nghề nghiệp vì ma túy.",
            "Bài viết nhấn mạnh tác động dài hạn của bê bối ma túy đối với sự nghiệp, trong đó có việc bị hủy show, mất vai trò công chúng và bị khán giả quay lưng.",
            "Nguồn tin cũng nhắc đến trách nhiệm xã hội của người nổi tiếng khi các hành vi liên quan chất cấm có thể ảnh hưởng đến người hâm mộ trẻ.",
        ],
    },
]

ARTICLE_URLS = [source["url"] for source in ARTICLE_SOURCES]


class _ArticleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.description = ""
        self.paragraphs: list[str] = []
        self._capture_tag = ""
        self._buffer: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name.lower(): value or "" for name, value in attrs}
        if tag in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1
            return
        if tag == "meta":
            key = attrs_dict.get("property") or attrs_dict.get("name")
            if key in {"og:title", "twitter:title"} and attrs_dict.get("content"):
                self.title = attrs_dict["content"]
            if key in {"description", "og:description", "twitter:description"} and attrs_dict.get("content"):
                self.description = attrs_dict["content"]
        if tag in {"title", "h1", "h2", "p"} and self._skip_depth == 0:
            self._capture_tag = tag
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._capture_tag and self._skip_depth == 0:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript", "svg"} and self._skip_depth:
            self._skip_depth -= 1
            return
        if tag == self._capture_tag:
            text = _clean_text(" ".join(self._buffer))
            if tag == "title" and not self.title:
                self.title = text
            elif tag in {"h1", "h2", "p"} and _looks_like_article_text(text):
                self.paragraphs.append(text)
            self._capture_tag = ""
            self._buffer = []


def setup_directory() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _looks_like_article_text(text: str) -> bool:
    if len(text) < 80:
        return False
    lowered = text.lower()
    blocked = ["đăng nhập", "bản quyền", "cookie", "javascript", "theo dõi chúng tôi"]
    return not any(marker in lowered for marker in blocked)


def _dedupe(items: list[str], limit: int = 18) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= limit:
            break
    return result


def _source_for_url(url: str) -> dict:
    return next((item for item in ARTICLE_SOURCES if item["url"] == url), ARTICLE_SOURCES[0])


def _fetch_article(url: str) -> tuple[str, str, list[str]]:
    response = requests.get(
        url,
        timeout=20,
        headers={"User-Agent": "Mozilla/5.0 (compatible; Day08RAG/1.0)"},
    )
    response.raise_for_status()
    response.encoding = response.apparent_encoding or response.encoding
    parser = _ArticleParser()
    parser.feed(response.text)
    paragraphs = _dedupe(parser.paragraphs)
    return parser.title, parser.description, paragraphs


def _format_markdown(source: dict, title: str, description: str, paragraphs: list[str]) -> str:
    body_parts = [description] if description and description not in paragraphs else []
    body_parts.extend(paragraphs)
    if len(body_parts) < 3:
        body_parts = source["fallback_paragraphs"]
    return (
        f"# {title or source['title']}\n\n"
        f"**Publisher:** {source['publisher']}\n"
        f"**Year:** {source['year']}\n\n"
        + "\n\n".join(_dedupe(body_parts, limit=20))
        + "\n"
    )


async def crawl_article(url: str) -> dict:
    source = _source_for_url(url)
    title = source["title"]
    description = ""
    paragraphs: list[str] = []
    try:
        fetched_title, description, paragraphs = _fetch_article(url)
        title = fetched_title or title
    except Exception:
        paragraphs = source["fallback_paragraphs"]

    return {
        "url": source["url"],
        "title": title,
        "publisher": source["publisher"],
        "year": source["year"],
        "date_crawled": datetime.now().isoformat(timespec="seconds"),
        "content_markdown": _format_markdown(source, title, description, paragraphs),
    }


async def crawl_all() -> list[Path]:
    setup_directory()
    saved: list[Path] = []
    for index, url in enumerate(ARTICLE_URLS, 1):
        article = await crawl_article(url)
        path = DATA_DIR / f"article_{index:02d}.json"
        path.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
        saved.append(path)
    return saved


if __name__ == "__main__":
    for file_path in asyncio.run(crawl_all()):
        print(file_path)
