"""Audit finding F8 (2026-12-29): a stored evidence link points only to rows that are stored.

An analysis stores at most eight articles and eight groups, but it stored up to twelve links, so
with more than eight headlines some links pointed to rows that do not exist.
"""

from __future__ import annotations

import pytest

from crypto_probability_engine.adapters.http_client import PublicHttpClient
from crypto_probability_engine.api import analysis_service
from crypto_probability_engine.api.schemas import AnalysisMode
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.news.adapters import gdelt
from crypto_probability_engine.news.contract import build_news_blocks


def news_payload(monkeypatch, titles: list[str]) -> dict:
    articles = [
        {"title": title, "url": f"https://news.invalid/{n}", "seendate": "20261228T120000Z"}
        for n, title in enumerate(titles)
    ]
    # The source remembers its answers for a while: every case starts without one.
    for remembered in ("_CACHE_BY_QUERY", "_LAST_OUTBOUND_BY_QUERY", "_COOLDOWN_UNTIL_BY_QUERY"):
        monkeypatch.setattr(gdelt, remembered, {})
    monkeypatch.setattr(PublicHttpClient, "get_json", lambda *_a, **_k: {"articles": articles})
    blocks = build_news_blocks(
        analysis_mode=AnalysisMode.NEWS_ADDON, symbol="AVAX/USDT",
        settings=Settings(data_mode="live"),
    )
    return {**blocks, "run_id": "run_r", "normalized_symbol": "AVAX/USDT"}


def stored(payload: dict) -> tuple[list[dict], list[dict], list[dict]]:
    work = analysis_service._persistence_work(  # noqa: SLF001
        payload, "OK", consume_pending=False
    )
    return list(work.news_items), list(work.news_clusters), list(work.news_evidence_links)


@pytest.mark.parametrize("headlines", [1, 4, 8, 9, 12, 20])
def test_no_stored_link_points_to_a_row_that_is_not_stored(monkeypatch, headlines: int) -> None:
    payload = news_payload(monkeypatch, [f"Inflation report {n}" for n in range(headlines)])
    articles, groups, links = stored(payload)
    kept = min(headlines, 8)
    assert (len(articles), len(groups)) == (kept, kept)
    assert {link["item_id"] for link in links} <= {row["item_id"] for row in articles}
    assert {link["cluster_id"] for link in links} <= {row["cluster_id"] for row in groups}
    assert links, "the stored articles keep their links"


@pytest.mark.parametrize("headlines", [0, 1, 4, 8])
def test_with_eight_headlines_or_fewer_every_link_is_stored_as_before(
    monkeypatch, headlines: int
) -> None:
    payload = news_payload(monkeypatch, [f"Inflation report {n}" for n in range(headlines)])
    assert stored(payload)[2] == [
        {
            "run_id": "run_r",
            "cluster_id": link["cluster_id"],
            "item_id": link["url_hash"],
            "evidence_type": "ADVISORY_NEWS_METADATA",
            "relevance_score": link["relevance_score"],
        }
        for link in payload["news_evidence"]["links"]
    ]
    assert len(payload["news_evidence"]["links"]) == headlines


def test_a_link_needs_both_its_article_and_its_group() -> None:
    def article(key: str, group: str) -> dict:
        return {"url_hash": key, "title": key, "url": f"https://news.invalid/{key}",
                "cluster_id": group}

    def link(key: str, group: str) -> dict:
        return {"url_hash": key, "title_hash": f"t-{key}", "cluster_id": group,
                "relevance_score": 0.5}

    payload = {
        "run_id": "run_r",
        "macro_context": {"items": [article("a1", "g1")]},
        "micro_news_context": {"items": [article("a2", "g2"), article("a3", "g9")]},
        "news_evidence": {
            "clusters": [{"cluster_id": "g1", "representative_title": "one"},
                         {"cluster_id": "g2", "representative_title": "two"},
                         {"cluster_id": "g3", "representative_title": "three"}],
            "links": [link("a1", "g1"), link("a2", "g2"), link("a3", "g9"), link("a4", "g3")],
        },
    }
    rows = analysis_service._news_evidence_link_rows(payload)  # noqa: SLF001
    assert [(row["item_id"], row["cluster_id"]) for row in rows] == [("a1", "g1"), ("a2", "g2")]
    assert len(payload["news_evidence"]["links"]) == 4, "the analysis itself is not changed"
