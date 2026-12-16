from macoder.rag.ingest import chunk_markdown, tokenize
from macoder.rag.retrieve import BM25Retriever, format_passages


def test_chunks_carry_heading_sources():
    chunks = chunk_markdown("c", "GUIDE.md", "# Title\nintro\n## Rounding\nhalf up\n### Edge\nzero\n")
    assert [c.source for c in chunks] == ["GUIDE.md § Title", "GUIDE.md § Title › Rounding",
                                          "GUIDE.md § Title › Rounding › Edge"]


def test_tokenize_splits_identifiers():
    assert tokenize("round_money ROUND_HALF_UP isWeekend") == ["round", "money", "round", "half", "up", "weekend"]


def test_bm25_finds_the_right_guideline(knowledge_db):
    r = BM25Retriever(knowledge_db)
    top = r.search("tax applied before or after the discount on an invoice", ["ledger", "shared"], k=2)
    assert top[0].source == "GUIDELINES.md § ledger guidelines › Invoices"
    top = r.search("business days between friday and monday", ["datewise"], k=1)
    assert "Business days" in top[0].source
    assert "source: " in format_passages(top)


def test_collections_are_isolated(knowledge_db):
    r = BM25Retriever(knowledge_db)
    assert all("ledger" not in p.source for p in r.search("rounding half up cents", ["textkit"], k=5))
