
import json
import hashlib
import feedparser
import re
import html
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse, urlencode
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor

OUTPUT = Path("news_feed.json")
NOW = datetime.now(timezone.utc)

# 既存の直接RSS
DIRECT_FEEDS = [
    ("Dezeen", "https://www.dezeen.com/feed/"),
    ("ArchDaily", "https://www.archdaily.com/rss"),
    ("ARTnews", "https://www.artnews.com/feed/"),
    ("architecturephoto", "https://architecturephoto.net/feed/"),
    ("Archinect", "https://archinect.com/feed/1"),
    ("The Architect's Newspaper", "https://www.archpaper.com/feed/"),
    ("Hyperallergic", "https://hyperallergic.com/feed/"),
]

# 現地の言語によるニュース検索
REGIONS = [
    ("日本", "JP", "ja",
     "現代美術 OR 美術館 OR 芸術祭 OR 建築展",
     "建築 OR 都市計画 OR 建築保存 OR 設計競技"),

    ("韓国", "KR", "ko",
     "현대미술 OR 미술관 OR 비엔날레",
     "건축 OR 도시재생 OR 건축문화"),

    ("台湾", "TW", "zh-TW",
     "當代藝術 OR 美術館 OR 雙年展",
     "建築 OR 都市更新 OR 文化資產"),

    ("香港", "HK", "zh-TW",
     "當代藝術 OR 藝術展覽 OR 博物館",
     "建築 OR 城市規劃 OR 歷史建築"),

    ("中国", "CN", "zh-CN",
     "当代艺术 OR 美术馆 OR 双年展",
     "建筑 OR 城市更新 OR 建筑遗产"),

    ("フランス", "FR", "fr",
     "art contemporain OR musée OR biennale",
     "architecture OR urbanisme OR patrimoine"),

    ("ドイツ", "DE", "de",
     "Gegenwartskunst OR Museum OR Kunstbiennale",
     "Architektur OR Stadtplanung OR Denkmalschutz"),

    ("イタリア", "IT", "it",
     "arte contemporanea OR museo OR biennale",
     "architettura OR urbanistica OR patrimonio"),

    ("スペイン", "ES", "es",
     "arte contemporáneo OR museo OR bienal",
     "arquitectura OR urbanismo OR patrimonio"),

    ("ブラジル", "BR", "pt-BR",
     "arte contemporânea OR museu OR bienal",
     "arquitetura OR urbanismo OR patrimônio"),

    ("メキシコ", "MX", "es",
     "arte contemporáneo OR museo OR bienal",
     "arquitectura OR espacio público OR patrimonio"),

    ("インドネシア", "ID", "id",
     "seni rupa OR museum OR biennale",
     "arsitektur OR tata kota OR cagar budaya"),

    ("インド", "IN", "en",
     "contemporary art OR museum OR biennale",
     "architecture OR urban planning OR heritage"),

    ("中東", "AE", "ar",
     "الفن المعاصر OR متحف OR بينالي",
     "العمارة OR التخطيط الحضري OR التراث"),

    ("南アフリカ", "ZA", "en",
     "contemporary art OR museum OR exhibition",
     "architecture OR urban development OR heritage"),

    ("オーストラリア", "AU", "en",
     "contemporary art OR museum OR biennale",
     "architecture OR urban planning OR heritage"),

    ("北米・国際", "US", "en",
     "contemporary art OR museum OR biennale",
     "architecture OR urban planning OR heritage"),
]

# 重点メディア・一次情報
MEDIA_GROUPS = {
    "国際アート": [
        "e-flux.com",
        "artforum.com",
        "artreview.com",
        "frieze.com",
        "theartnewspaper.com",
        "artnews.com",
        "hyperallergic.com",
        "ocula.com",
    ],
    "アジアのアート": [
        "artasiapacific.com",
        "artouch.com",
        "artomity.art",
        "artandmarket.net",
        "monthlyart.com",
        "artincolor.co.kr",
        "artron.net",
    ],
    "日本のアート": [
        "bijutsutecho.com",
        "artscape.jp",
        "tokyoartbeat.com",
        "ncar.artmuseums.go.jp",
    ],
    "日本の建築": [
        "architecturephoto.net",
        "mag.tecture.jp",
        "shinkenchiku.online",
        "kenchikutouron.com",
    ],
    "欧州のアート": [
        "lequotidiendelart.com",
        "beauxarts.com",
        "monopol-magazin.de",
        "artribune.com",
        "exibart.com",
        "masdearte.com",
    ],
    "アフリカ・中南米": [
        "contemporaryand.com",
        "artafricamagazine.org",
        "terremoto.mx",
        "artishockrevista.com",
        "artealdia.com",
    ],
    "建築批評・都市": [
        "architectural-review.com",
        "placesjournal.org",
        "archpaper.com",
        "archinect.com",
        "domusweb.it",
        "architectsjournal.co.uk",
    ],
    "アジアの建築": [
        "vmspace.com",
        "gooood.cn",
        "archiposition.com",
        "art4d.com",
        "futurarc.com",
        "stirworld.com",
    ],
    "欧州・その他の建築": [
        "baunetz.de",
        "bauwelt.de",
        "amc-archi.com",
        "arquitecturaviva.com",
        "metalocus.es",
        "architectureau.com",
        "canadianarchitect.com",
        "arqa.com",
    ],
    "文化遺産・文化政策": [
        "unesco.org",
        "icom.museum",
        "icomos.org",
        "docomomo.com",
        "bunka.go.jp",
    ],
    "国際芸術祭・美術館": [
        "labiennale.org",
        "documenta.de",
        "gwangjubiennale.org",
        "sharjahart.org",
        "tate.org.uk",
        "moma.org",
        "centrepompidou.fr",
    ],
}

# 優先表示するテーマ
IMPORTANT = [
    r"museum|biennal|biennial|triennal",
    r"heritage|preservation|conservation",
    r"cultural policy|public space|urban regeneration",
    r"architecture competition|housing crisis",
    r"curator|retrospective|institution",
    r"美術館|博物館|芸術祭|国際展|文化政策",
    r"建築保存|文化遺産|歴史的建築|公共空間",
    r"設計競技|再開発|建築教育|回顧展",
    r"미술관|비엔날레|도시재생",
    r"美術館|雙年展|文化資產|城市更新",
    r"musée|patrimoine|urbanisme",
    r"museum|denkmal|stadtplanung",
    r"museo|bienal|patrimonio",
    r"museu|patrimônio|urbanismo",
]

# 求人・広告など
EXCLUDE = [
    r"【ap job更新】",
    r"job vacancy|job opening|now hiring",
    r"求人|スタッフ募集中|設計スタッフ.*募集",
    r"dezeen showroom",
    r"black friday|cyber monday",
    r"press release distribution service",
]


def clean(value):
    value = html.unescape(str(value or ""))
    value = re.sub(r"<[^>]+>", " ", value)
    return " ".join(value.split())


def valid_url(url):
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.netloc)


def search_url(query, country="US", lang="en"):
    language = lang.split("-")[0]

    # 中国語は繁体字・簡体字を区別
    edition = lang if lang.startswith("zh") else language

    params = {
        "q": query + " when:7d",
        "hl": lang,
        "gl": country,
        "ceid": f"{country}:{edition}",
    }

    return "https://news.google.com/rss/search?" + urlencode(params)


def score_article(text):
    score = 0
    for pattern in IMPORTANT:
        if re.search(pattern, text, re.I):
            score += 3
    return score


def excluded(text):
    return any(
        re.search(pattern, text, re.I)
        for pattern in EXCLUDE
    )


def classify(text, default):
    rules = [
        ("文化政策",
         r"cultural policy|文化政策|文化行政|arts funding"),
        ("文化遺産・保存",
         r"heritage|preservation|conservation|patrimoine|文化遺産|建築保存|歴史的建築"),
        ("芸術祭・ビエンナーレ",
         r"biennal|biennial|triennal|bienal|芸術祭|双年展|雙年展|비엔날레"),
        ("美術館・文化施設",
         r"museum|musée|museo|museu|美術館|博物館|미술관"),
        ("都市・公共空間",
         r"urban planning|urban regeneration|public space|urbanisme|都市計画|再開発|公共空間"),
        ("建築教育・研究",
         r"architecture education|design courses|建築教育|設計教育"),
        ("建築賞・設計競技",
         r"architecture award|design competition|建築賞|設計競技|コンペ"),
    ]

    for category, pattern in rules:
        if re.search(pattern, text, re.I):
            return category

    return default


def get_feed(job):
    name, url, region, default = job

    try:
        request = Request(
            url,
            headers={
                "User-Agent": "ArtArchitectureDaily/2.0 RSS Reader"
            }
        )

        with urlopen(request, timeout=15) as response:
            content = response.read(8_000_000)

        feed = feedparser.parse(content)

        if not feed.entries:
            raise ValueError("No entries found")

        results = []

        for entry in feed.entries:
            title = clean(entry.get("title", ""))
            link = entry.get("link", "")
            summary = clean(entry.get("summary", ""))

            if not title or not valid_url(link):
                continue

            source = entry.get("source", {})
            publisher = source.get("title", name)

            suffix = " - " + publisher
            if title.endswith(suffix):
                title = title[:-len(suffix)]

            # Google Newsでは説明欄が見出しの
            # 繰り返しである場合が多いため省略
            if "news.google.com" in url:
                summary = ""

            text = title + " " + summary

            if excluded(text):
                continue

            published = entry.get("published_parsed")
            date = None

            if published:
                date = datetime(
                    *published[:6],
                    tzinfo=timezone.utc
                )

                if date < NOW - timedelta(days=30):
                    continue

            article_id = hashlib.sha256(
                link.encode("utf-8")
            ).hexdigest()[:20]

            results.append({
                "id": article_id,
                "title": title,
                "summary": summary[:300],
                "publisher": publisher,
                "category": classify(text, default),
                "region": region,
                "url": link,
                "date": date.isoformat() if date else None,
                "importance": score_article(text),
                "collection_method": (
                    "search" if "news.google.com" in url
                    else "rss"
                ),
            })

        print(f"OK: {name}: {len(results)}")
        return name, results, None

    except Exception as error:
        print(f"ERROR: {name}: {error}")
        return name, [], str(error)


def make_jobs():
    jobs = []

    for name, url in DIRECT_FEEDS:
        region = (
            "日本" if name == "architecturephoto"
            else "国際"
        )

        category = (
            "アート"
            if name in ("ARTnews", "Hyperallergic")
            else "建築"
        )

        jobs.append((name, url, region, category))

    # 各地域の現地語検索
    for region, country, lang, art, architecture in REGIONS:
        jobs.append((
            region + "・アート検索",
            search_url(art, country, lang),
            region,
            "アート"
        ))

        jobs.append((
            region + "・建築検索",
            search_url(architecture, country, lang),
            region,
            "建築"
        ))

    # 専門メディアを指定して検索
    for group, domains in MEDIA_GROUPS.items():
        for domain in domains:
            category = (
                "建築" if "建築" in group else "アート"
            )

            jobs.append((
                domain,
                search_url("site:" + domain),
                "専門メディア",
                category
            ))

    return jobs


def normalize_title(title):
    return re.sub(
        r"[\W_]+", "",
        title.casefold()
    )


def collect_news():
    articles = {}
    successful = []
    errors = []

    if OUTPUT.exists():
        old = json.loads(
            OUTPUT.read_text(encoding="utf-8")
        )

        for article in old.get("articles", []):
            text = (
                article.get("title", "") + " " +
                article.get("summary", "")
            )

            if excluded(text):
                continue

            article["importance"] = score_article(text)
            article["category"] = classify(
                text, article.get("category", "その他")
            )
            articles[article["id"]] = article

    jobs = make_jobs()

    with ThreadPoolExecutor(max_workers=8) as pool:
        for name, results, error in pool.map(get_feed, jobs):
            if error:
                errors.append({
                    "publisher": name,
                    "error": error
                })
                continue

            successful.append(name)

            for article in results:
                articles[article["id"]] = article

    if not successful:
        raise RuntimeError("All news sources failed")

    # 同じ見出し・媒体の重複を除外
    unique = {}

    for article in articles.values():
        key = (
            normalize_title(article["title"]),
            article["publisher"].casefold()
        )

        previous = unique.get(key)

        if previous is None:
            unique[key] = article

        elif article.get("collection_method") == "rss":
            unique[key] = article

    result = {
        "updated_at": NOW.isoformat(),
        "successful_sources": successful,
        "errors": errors,
        "articles": sorted(
            unique.values(),
            key=lambda a: (
                a.get("importance", 0),
                a.get("date") or ""
            ),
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

    print(f"Search jobs: {len(jobs)}")
    print(f"Successful jobs: {len(successful)}")
    print(f"Total articles: {len(result['articles'])}")


if __name__ == "__main__":
    collect_news()
