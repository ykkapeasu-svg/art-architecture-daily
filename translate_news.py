
import json
import hashlib
import re
import time
from pathlib import Path
from collections import defaultdict

import argostranslate.package as package
import argostranslate.translate as translate
from langdetect import detect, DetectorFactory

DetectorFactory.seed = 0

NEWS = Path("news_feed.json")
CACHE = Path("translations.json")

# 1回の処理時間を制限する。
# 残りは次回の自動実行で翻訳する。
MAX_SECONDS = 1500
START = time.monotonic()

data = json.loads(NEWS.read_text(encoding="utf-8"))

cache = (
    json.loads(CACHE.read_text(encoding="utf-8"))
    if CACHE.exists() else {}
)

def save():
    temp = CACHE.with_suffix(".tmp")
    temp.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temp.replace(CACHE)

def title_key(title):
    return hashlib.sha256(
        title.strip().encode("utf-8")
    ).hexdigest()

def language(title):
    if re.search(r"[\u3040-\u30ff]", title):
        return "ja"

    try:
        lang = detect(title)

        return {
            "zh-cn": "zh",
            "zh-tw": "zt",
        }.get(lang, lang)
    except Exception:
        return None

groups = defaultdict(list)

articles = sorted(
    data.get("articles", []),
    key=lambda a: (
        a.get("date") or "",
        a.get("importance", 0)
    ),
    reverse=True
)

for article in articles:
    title = article.get("title", "").strip()

    if not title:
        continue

    key = title_key(title)

    if key in cache:
        continue

    lang = language(title)

    if lang == "ja":
        continue

    if lang:
        groups[lang].append((key, title))

if not groups:
    print("No untranslated headlines")
    raise SystemExit(0)

package.update_package_index()

available = {
    (p.from_code, p.to_code): p
    for p in package.get_available_packages()
    if p.type == "translate"
}

installed = {
    (p.from_code, p.to_code)
    for p in package.get_installed_packages()
}

def install_pair(source, target):
    pair = (source, target)

    if pair in installed:
        return True

    model = available.get(pair)

    if not model:
        return False

    print("Installing:", source, target)

    package.install_from_path(model.download())
    installed.add(pair)

    return True

def prepare_route(lang):
    if install_pair(lang, "ja"):
        return True

    if lang != "en":
        return (
            install_pair(lang, "en")
            and install_pair("en", "ja")
        )

    return False

count = 0

for lang, items in groups.items():

    if time.monotonic() - START > MAX_SECONDS:
        break

    try:
        if not prepare_route(lang):
            print("Unsupported language:", lang)
            continue

        languages = {
            x.code: x
            for x in translate.get_installed_languages()
        }

        translator = languages[lang].get_translation(
            languages["ja"]
        )

    except Exception as error:
        print("Model error:", lang, error)
        continue

    for key, title in items:

        if time.monotonic() - START > MAX_SECONDS:
            break

        if key in cache:
            continue

        try:
            result = translator.translate(title).strip()

            if result and result != title:
                cache[key] = result
                count += 1

            if count % 20 == 0:
                save()

        except Exception as error:
            print("Translation error:", error)

    save()

save()
print("New translations:", count)
print("Total cached translations:", len(cache))
