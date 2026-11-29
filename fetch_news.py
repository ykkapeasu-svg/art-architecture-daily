
import json
import hashlib
import feedparser
import re
import html
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

# ニュース収集先（初期設定）
FEEDS = [
    ("Dezeen", "建築", "海外",
     "https://www.dezeen.com/feed/"),
    ("ArchDaily", "建築", "海外",
     "https://www.archdaily.com/rss"),
    ("Archinect", "建築", "海外",
     "https://archinect.com/feed/1"),
    ("The Architect's Newspaper", "建築・都市", "海外",
     "https://www.archpaper.com/feed/"),
    ("Hyperallergic", "アート", "海外",
     "https://hyperallergic.com/feed/"),
    ("ARTnews", "アート", "海外",
     "https://www.artnews.com/feed/"),
    ("architecturephoto", "建築", "日本",
     "https://architecturephoto.net/feed/"),
]

OUTPUT = Path("news_feed.json")


def clean(text):
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", "", text)
    return " ".join(text.split())


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def collect_news():
    articles = {}
    errors = []
    successful = []

    if OUTPUT.exists():
        old = json.loads(OUTPUT.read_text(encoding="utf-8"))
        for article in old.get("articles", []):
            articles[article["id"]] = article

    for publisher, category, region, url in FEEDS:
        try:
            feed = feedparser.parse(url)

            if not feed.entries:
                raise ValueError("No entries found")

            for entry in feed.entries:
                link = entry.get("link", "")
                title = clean(entry.get("title", ""))

                if not valid_url(link) or not title:
                    continue

                article_id = hashlib.sha256(
                    link.encode("utf-8")
                ).hexdigest()[:20]

                published = entry.get("published_parsed")
                date = None

                if published:
                    date = datetime(
                        *published[:6], tzinfo=timezone.utc
                    ).isoformat()

                articles[article_id] = {
                    "id": article_id,
                    "title": title,
                    "summary": clean(
                        entry.get("summary", "")
                    )[:500],
                    "publisher": publisher,
                    "category": category,
                    "region": region,
                    "url": link,
                    "date": date,
                }

            successful.append(publisher)
            print(f"OK: {publisher}")

        except Exception as error:
            errors.append({
                "publisher": publisher,
                "error": str(error)
            })
            print(f"ERROR: {publisher}: {error}")

    if not successful:
        raise RuntimeError("All news feeds failed")

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "successful_sources": successful,
        "errors": errors,
        "articles": sorted(
            articles.values(),
            key=lambda article: article["date"] or "",
            reverse=True
        )
    }

    OUTPUT.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"Total: {len(articles)} articles")


if __name__ == "__main__":
    collect_news()
