import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
import feedparser

# Public RSS feeds (includes Agencia Espacial Española & NASA)
FEEDS = [
    {"name": "Agencia Espacial Española (AEE)", "region": "ES", "url": "https://www.aee.gob.es/rss.xml"},
    {"name": "NASA", "region": "US", "url": "https://www.nasa.gov/feed/"},
    {"name": "ESA Connectivity & Space", "region": "EU", "url": "https://www.esa.int/rssfeed/Our_Activities/Telecommunications_Integrated_Applications"},
    {"name": "EUSPA Newsroom", "region": "EU", "url": "https://www.euspa.europa.eu/rss.xml"},
    {"name": "SpaceNews", "region": "US", "url": "https://spacenews.com/feed/"},
    {"name": "Payload Space", "region": "US", "url": "https://payloadspace.com/feed/"},
    {"name": "SpaceWatch.Global", "region": "EU", "url": "https://spacewatch.global/feed/"},
    {"name": "Via Satellite", "region": "US/Global", "url": "https://www.satellitetoday.com/feed/"},
    {"name": "Infoespacial", "region": "ES", "url": "https://www.infoespacial.com/rss/"},
]

# Mandatory keyword filter
KEYWORDS_FILTRO = [
    "telecomunicaciones", "telecommunications", "telecom",
    "espacio", "space",
    "govsatcom",
    "iris2", "iris²",
    "satcom"
]

# Keywords to classify into Events vs News
KEYWORDS_EVENTOS = [
    "webinar", "course", "curso", "workshop", "conference", "conferencia",
    "summit", "event", "evento", "training", "symposium", "simposio",
    "registration", "register", "inscripción", "call for papers", "jornada",
    "congreso", "encuentro", "forum", "foro"
]

DATA_FILE = Path("data/radar.json")

def clean_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return " ".join(text.split())[:220]

def matches_filter(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".lower()
    return any(k in blob for k in KEYWORDS_FILTRO)

def classify(title: str, summary: str) -> str:
    blob = f"{title} {summary}".lower()
    if any(k in blob for k in KEYWORDS_EVENTOS):
        return "eventos"
    return "noticias"

def parse_date(entry) -> datetime:
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed:
            return datetime(*parsed[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)

def load_existing_items():
    """Load previously saved items so we build a monthly/yearly archive."""
    if not DATA_FILE.exists():
        return {"noticias": [], "eventos": []}
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        items = data.get("items", {})
        return {
            "noticias": items.get("noticias", []),
            "eventos": items.get("eventos", [])
        }
    except Exception:
        return {"noticias": [], "eventos": []}

def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=15)
    buckets = load_existing_items()

    # Track existing URLs to avoid duplicates
    seen_links = {
        "noticias": {item["link"] for item in buckets["noticias"]},
        "eventos": {item["link"] for item in buckets["eventos"]},
    }

    for source in FEEDS:
        try:
            feed = feedparser.parse(source["url"])
            for entry in feed.entries[:25]:
                pub_date = parse_date(entry)
                if pub_date < cutoff:
                    continue
                link = getattr(entry, "link", "")
                if not link:
                    continue
                title = clean_html(getattr(entry, "title", ""))
                summary = clean_html(getattr(entry, "summary", ""))
                if not matches_filter(title, summary):
                    continue
                category = classify(title, summary)
                if link in seen_links[category]:
                    continue

                seen_links[category].add(link)
                buckets[category].append({
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "source": source["name"],
                    "region": source["region"],
                    "date": pub_date.strftime("%Y-%m-%d"),
                    "year": pub_date.strftime("%Y"),
                    "month": pub_date.strftime("%m")
                })
        except Exception as e:
            print(f"Skipping {source['name']}: {e}")

    # Ensure legacy entries have year/month fields and sort newest first
    for key in buckets:
        for item in buckets[key]:
            if "date" in item and len(item["date"]) >= 7:
                item.setdefault("year", item["date"][:4])
                item.setdefault("month", item["date"][5:7])
        buckets[key] = sorted(buckets[key], key=lambda x: x.get("date", ""), reverse=True)

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "period": "Archive (bi-weekly updates)",
        "stats": {k: len(v) for k, v in buckets.items()},
        "items": buckets
    }

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
