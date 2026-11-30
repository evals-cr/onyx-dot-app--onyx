"""Unit tests for the playground's page cap on a web crawl."""

from collections.abc import Iterator
from unittest.mock import patch

import pytest

from onyx.configs.constants import DocumentSource
from onyx.connectors.models import Document, SlimDocument, TextSection
from onyx.connectors.web.connector import (
    ScrapeResult,
    ScrapeSessionContext,
    WebConnector,
)

BASE = "https://example.com"
ROOT = f"{BASE}/"
# The root links to three pages; the pages link nowhere.
LINKS: dict[str, set[str]] = {ROOT: {f"{BASE}/b", f"{BASE}/a", f"{BASE}/c"}}


def _document(url: str) -> Document:
    return Document(
        id=url,
        sections=[TextSection(link=url, text="x")],
        source=DocumentSource.WEB,
        semantic_identifier=url,
        metadata={},
    )


class _FakeSite:
    """Stands in for `_do_scrape`: records the pages fetched, queues the links
    of each page, and returns a document for every page but `no_doc`."""

    def __init__(self, no_doc: str | None = None) -> None:
        self.no_doc = no_doc
        self.fetched: list[str] = []

    def scrape(
        self,
        index: int,  # noqa: ARG002
        initial_url: str,
        session_ctx: ScrapeSessionContext,
        slim: bool = False,  # noqa: ARG002
    ) -> ScrapeResult:
        self.fetched.append(initial_url)
        session_ctx.queue_links(LINKS.get(initial_url, set()))
        result = ScrapeResult()
        if initial_url != self.no_doc:
            result.doc = _document(initial_url)
        return result


@pytest.fixture
def connector() -> Iterator[WebConnector]:
    """A recursive crawl of the fake site, with the browser stubbed out."""
    with (
        patch("onyx.connectors.web.connector.ScrapeSessionContext.initialize"),
        patch("onyx.connectors.web.connector.check_internet_connection"),
        patch("onyx.connectors.web.connector.protected_url_check"),
    ):
        yield WebConnector(base_url=ROOT, web_connector_type="recursive")


def _crawl(
    connector: WebConnector, site: _FakeSite, cap: int | None, slim: bool = False
) -> list[str]:
    """Runs the crawl under `cap` and returns the ids emitted, in order."""
    with (
        patch("onyx.connectors.web.connector.CRAWL_PAGE_CAP", cap),
        patch.object(WebConnector, "_do_scrape", side_effect=site.scrape),
    ):
        batches = (
            connector.retrieve_all_slim_docs() if slim else connector.load_from_state()
        )
        return [
            doc.id
            for batch in batches
            for doc in batch
            if isinstance(doc, Document | SlimDocument)
        ]


def test_links_are_queued_in_sorted_order_without_the_visited() -> None:
    session_ctx = ScrapeSessionContext(ROOT, [ROOT])
    session_ctx.visited_links.add(f"{BASE}/b")
    session_ctx.queue_links({f"{BASE}/c", f"{BASE}/a", f"{BASE}/b"})
    assert session_ctx.to_visit == [ROOT, f"{BASE}/a", f"{BASE}/c"]


def test_the_crawl_stops_at_the_cap(connector: WebConnector) -> None:
    """The root and the last of its sorted links (the queue is a stack); the
    other two links stay unfetched."""
    site = _FakeSite()
    ids = _crawl(connector, site, cap=2)
    assert ids == [ROOT, f"{BASE}/c"]
    assert site.fetched == [ROOT, f"{BASE}/c"]


def test_the_cap_counts_pages_emitted_not_pages_fetched(
    connector: WebConnector,
) -> None:
    """A fetched page that gives no document (skipped, a duplicate) does not
    use up the cap."""
    site = _FakeSite(no_doc=f"{BASE}/c")
    ids = _crawl(connector, site, cap=2)
    assert ids == [ROOT, f"{BASE}/b"]
    assert site.fetched == [ROOT, f"{BASE}/c", f"{BASE}/b"]


def test_the_slim_crawl_stops_at_the_same_pages(connector: WebConnector) -> None:
    """Pruning runs the slim crawl; it sees the pages the index run emitted."""
    ids = _crawl(connector, _FakeSite(), cap=2, slim=True)
    assert ids == [ROOT, f"{BASE}/c"]


def test_no_cap_crawls_every_page(connector: WebConnector) -> None:
    ids = _crawl(connector, _FakeSite(), cap=None)
    assert sorted(ids) == sorted([ROOT, *LINKS[ROOT]])
