import asyncio

import httpx
import pytest

from app.data.facts import FACTS
from app.services.news import CATEGORIES, NewsService, clean_text, parse_feed

RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><title>Diario Bosque</title>
<item><title>Titular &amp; uno</title><link>https://ejemplo.org/1</link>
<description>&lt;p&gt;Resumen &lt;b&gt;con&lt;/b&gt; HTML&lt;/p&gt;</description>
<pubDate>Mon, 07 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Malicioso</title><link>javascript:alert(1)</link></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Revista Cielo</title>
<entry><title>Nueva nebulosa</title><link rel="alternate" href="https://cielo.org/n"/>
<summary>Una nube de gas</summary><updated>2026-12-01T00:00:00Z</updated></entry>
</feed>"""


def test_facts_catalogue(client):
    all_facts = client.get("/api/facts").json()
    assert len(all_facts) == len(FACTS) >= 30
    for cat in ("cuantica", "universo", "cultura"):
        subset = client.get(f"/api/facts?category={cat}").json()
        assert len(subset) >= 8 and {f["category"] for f in subset} == {cat}


def test_random_fact_respects_category_and_exclude(client):
    for _ in range(15):
        fact = client.get("/api/facts/random?category=universo&exclude=11").json()
        assert fact["category"] == "universo" and fact["id"] != 11
    assert client.get("/api/facts/random?category=magia").status_code == 422


@pytest.mark.parametrize("category", list(CATEGORIES))
def test_news_fallback_when_offline(client, category):
    edition = client.get(f"/api/news?category={category}&limit=2").json()
    assert edition["category"] == category and edition["live"] is False
    assert 1 <= len(edition["items"]) <= 2
    assert all(i["link"].startswith("https://") for i in edition["items"])


def test_news_invalid_category(client):
    assert client.get("/api/news?category=deportes").status_code == 422


def test_parse_rss_cleans_html_and_drops_unsafe_links():
    items = parse_feed(RSS)
    assert len(items) == 1
    assert items[0].title == "Titular & uno"
    assert items[0].summary == "Resumen con HTML"
    assert items[0].source == "Diario Bosque"
    assert items[0].published == "2026-12-07"


def test_parse_atom():
    (item,) = parse_feed(ATOM)
    assert item.link == "https://cielo.org/n" and item.source == "Revista Cielo"


def test_parse_rejects_entity_bombs():
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><rss><channel><item><title>&b;</title></item></channel></rss>'
    with pytest.raises(Exception):
        parse_feed(bomb)


def test_clean_text_truncates():
    assert clean_text("palabra " * 100, limit=30).endswith("…")


def test_live_edition_mixes_sources_and_caches():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "welivesecurity" in request.url.host:
            return httpx.Response(200, content=RSS)
        if "thehackernews" in str(request.url) or "feedburner" in request.url.host:
            return httpx.Response(200, content=ATOM)
        return httpx.Response(503)

    service = NewsService(transport=httpx.MockTransport(handler))
    edition = asyncio.run(service.edition("ciberseguridad", limit=5))
    assert edition.live is True
    assert [i.title for i in edition.items] == ["Titular & uno", "Nueva nebulosa"]
    n_calls = len(calls)
    asyncio.run(service.edition("ciberseguridad", limit=5))
    assert len(calls) == n_calls  # segunda lectura desde caché


def test_all_feeds_down_falls_back():
    service = NewsService(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    edition = asyncio.run(service.edition("ciencia", limit=3))
    assert edition.live is False and edition.items


def test_parse_feed_extracts_real_images():
    feed = b"""<?xml version="1.0"?>
<rss xmlns:media="http://search.yahoo.com/mrss/" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>F</title>
<item><title>A</title><link>https://a.org/1</link><media:thumbnail url="https://img.org/t.jpg"/></item>
<item><title>B</title><link>https://a.org/2</link><enclosure url="https://img.org/e.png" type="image/png"/></item>
<item><title>C</title><link>https://a.org/3</link><description>&lt;img alt="" src="https://img.org/c.jpg"&gt; texto</description></item>
<item><title>D</title><link>https://a.org/4</link><content:encoded><![CDATA[<p><img src="javascript:alert(1)"></p>]]></content:encoded></item>
<item><title>E</title><link>https://a.org/5</link><enclosure url="https://a.org/p.mp3" type="audio/mpeg"/></item>
</channel></rss>"""
    assert [i.image for i in parse_feed(feed)] == [
        "https://img.org/t.jpg", "https://img.org/e.png", "https://img.org/c.jpg", "", ""]
