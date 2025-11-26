# src/news_fetcher.py
import os, time
from datetime import datetime, timedelta
import requests, feedparser
from dotenv import load_dotenv
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
load_dotenv()

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")
analyzer = SentimentIntensityAnalyzer()

def query_newsapi(q, from_dt, to_dt, page=1):
    if not NEWSAPI_KEY:
        return []
    url = "https://newsapi.org/v2/everything"
    params = {"q": q, "from": from_dt.isoformat(), "to": to_dt.isoformat(), "language": "en",
              "sortBy":"relevancy", "pageSize":100, "page":page, "apiKey": NEWSAPI_KEY}
    r = requests.get(url, params=params, timeout=10)
    if r.status_code != 200:
        return []
    return r.json().get("articles", [])

def fetch_rss_terms(terms):
    # simple fallback: search top news RSS feeds and filter by keyword
    feeds = [
        "https://www.reutersagency.com/feed/?best-topics=markets", # example
        "https://www.reuters.com/finance",
        "https://www.bloomberg.com/feeds/podcasts/etf-report.xml"
    ]
    hits = []
    for f in feeds:
        try:
            d = feedparser.parse(f)
            for e in d.entries:
                txt = (e.get("title","")+" "+e.get("summary","")).lower()
                for t in terms:
                    if t.lower() in txt:
                        hits.append({"title": e.get("title"), "description": e.get("summary",""), "link": e.get("link")})
        except Exception:
            continue
    return hits

def sentiment_of_text(text):
    if not text: return 0.0
    s = analyzer.polarity_scores(text)
    return s["compound"]

def fetch_news_for_universe(symbols, lookback_hours=24):
    end = datetime.utcnow()
    start = end - timedelta(hours=lookback_hours)
    symbol_sent = {}
    for s in symbols:
        # search by symbol and company name (simple: symbol only)
        q = f'"{s}" OR {s}'
        articles = query_newsapi(q, start, end) if NEWSAPI_KEY else []
        if not articles:
            # fallback to rss search for symbol
            articles = fetch_rss_terms([s])
        # compute sentiment average
        scores = []
        for a in articles:
            txt = (a.get("title","") or "") + " " + (a.get("description","") or "")
            scores.append(sentiment_of_text(txt))
        avg = sum(scores)/len(scores) if scores else 0.0
        symbol_sent[s] = {"score": avg, "count": len(scores), "sample": articles[:3]}
    return symbol_sent
