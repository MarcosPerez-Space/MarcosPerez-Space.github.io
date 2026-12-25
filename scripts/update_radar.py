import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
import feedparser

# Feeds RSS públicos de tus fuentes (puedes añadir o quitar)
FEEDS = [
    {"name": "ESA Connectivity & Space", "region": "EU", "url": "https://www.esa.int/rssfeed/Our_Activities/Telecommunications_Integrated_Applications"},
    {"name": "EUSPA Newsroom", "region": "EU", "url": "https://www.euspa.europa.eu/rss.xml"},
    {"name": "SpaceNews", "region": "US", "url": "https://spacenews.com/feed/"},
    {"name": "Payload Space", "region": "US", "url": "https://payloadspace.com/feed/"},
    {"name": "SpaceWatch.Global", "region": "EU", "url": "https://spacewatch.global/feed/"},
    {"name": "Via Satellite", "region": "US/Global", "url": "https://www.satellitetoday.com/feed/"},
    {"name": "Infoespacial", "region": "ES", "url": "https://www.infoespacial.com/rss/"},
]

# Palabras clave para separar en tus 3 categorías
KEYWORDS_EVENTOS = [
    "webinar", "course", "curso", "workshop", "conference", "conferencia",
    "summit", "event", "evento", "training", "symposium", "simposio",
    "registration", "register", "inscripción", "call for papers"
]
KEYWORDS_DESCUBRIMIENTOS = [
    "optical", "laser", "quantum", "post-quantum", "breakthrough", "milestone",
    "first-ever", "world-first", "demonstrat", "test", "experiment",
    "study", "discovery", "descubrimiento", "direct-to-device", "6g", "ntn"
]

def clean_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    return " ".join(text.split())[:220]

def classify(title: str, summary: str) -> str:
    blob = f"{title} {summary}".lower()
    if any(k in blob for k in KEYWORDS_EVENTOS):
        return "cursos_eventos"
    if any(k in blob for k in KEYWORDS_DESCUBRIMIENTOS):
        return "descubrimientos"
    return "noticias"

def parse_date(entry) -> datetime:
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed:
            return datetime(*parsed[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)

def main():
    cutoff = datetime.now(timezone.utc) - timedelta(days=15)
    buckets = {"descubrimientos": [], "noticias": [], "cursos_eventos": []}

    for source in FEEDS:
        feed = feedparser.parse(source["url"])
        for entry in feed.entries[:20]:
            pub_date = parse_date(entry)
            if pub_date < cutoff:
                continue
            title = clean_html(getattr(entry, "title", ""))
            summary = clean_html(getattr(entry, "summary", ""))
            link = getattr(entry, "link", "")
            category = classify(title, summary)

            buckets[category].append({
                "title": title,
                "summary": summary,
                "link": link,
                "source": source["name"],
                "region": source["region"],
                "date": pub_date.strftime("%Y-%m-%d")
            })

    # Ordenar por fecha más reciente y limitar a 15 por bloque
    for key in buckets:
        buckets[key] = sorted(buckets[key], key=lambda x: x["date"], reverse=True)[:15]

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "period": "Últimos 15 días",
        "stats": {k: len(v) for k, v in buckets.items()},
        "items": buckets
    }

    out = Path("data/radar.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
