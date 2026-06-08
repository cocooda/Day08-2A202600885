import json
from pathlib import Path


def test_legal_markdown_does_not_contain_raw_binary_markers():
    legal_dir = Path("data/standardized/legal")
    md_files = list(legal_dir.glob("*.md"))
    assert md_files
    for path in md_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "\x00" not in text
        assert "%PDF-" not in text[:1000]
        assert "PK\x03\x04" not in text[:1000]


def test_news_articles_are_not_repeated_single_summary():
    news_dir = Path("data/landing/news")
    json_files = list(news_dir.glob("*.json"))
    assert len(json_files) >= 5
    for path in json_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        paragraphs = [
            paragraph.strip()
            for paragraph in data.get("content_markdown", "").split("\n\n")
            if len(paragraph.strip()) > 80
        ]
        assert len(paragraphs) >= 3
        assert len(set(paragraphs)) >= 3
