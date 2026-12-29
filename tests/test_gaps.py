"""Offline tests for evidence-backed gap analysis."""

from __future__ import annotations

from autoresearch.gaps import GapAgent, NegativeSearchResult
from autoresearch.models import Chunk, ExtractionCard, FieldEvidence

LIMITATION = "Long term outcomes were not assessed."


def _inputs() -> tuple[list[ExtractionCard], list[Chunk]]:
    cards: list[ExtractionCard] = []
    chunks: list[Chunk] = []
    for number in (1, 2):
        article_id = f"pmid:{number}"
        chunk_id = f"{article_id}:abstract:1"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                article_id=article_id,
                section="abstract",
                text=(f"Study {number}. Adults with cardiac disease. {LIMITATION}"),
            )
        )
        cards.append(
            ExtractionCard(
                article_id=article_id,
                limitations=[LIMITATION],
                population="Adults with cardiac disease",
                evidence=[
                    FieldEvidence(field="limitations", chunk_id=chunk_id, quote=LIMITATION),
                    FieldEvidence(
                        field="population",
                        chunk_id=chunk_id,
                        quote="Adults with cardiac disease",
                    ),
                ],
            )
        )
    return cards, chunks


def test_repeated_limitation_with_two_sources_and_negative_search_is_verified() -> None:
    cards, chunks = _inputs()
    analysis = GapAgent().analyze(
        cards=cards,
        chunks=chunks,
        topic="cardiology",
        negative_search=lambda query: (0, ["PubMed", "Europe PMC"], []),
    )
    gap = analysis.gaps[0]
    assert gap.status == "verified"
    assert len(gap.evidence) == 2
    assert gap.negative_search.hits == 0
    assert gap.negative_search.executed
    assert gap.negative_search.searched_at is not None
    assert set(gap.negative_search.sources) == {"PubMed", "Europe PMC"}
    assert analysis.distribution["population"] == {"adults with cardiac disease": 2}


def test_lexically_similar_limitations_keep_both_quotes_and_search_phrases() -> None:
    cards, chunks = _inputs()
    paraphrase = "Long-term outcomes were not evaluated."
    chunks[1] = chunks[1].model_copy(
        update={"text": f"Study 2. Adults with cardiac disease. {paraphrase}"}
    )
    cards[1] = cards[1].model_copy(
        update={
            "limitations": [paraphrase],
            "evidence": [
                FieldEvidence(
                    field="limitations",
                    chunk_id=chunks[1].chunk_id,
                    quote=paraphrase,
                ),
                FieldEvidence(
                    field="population",
                    chunk_id=chunks[1].chunk_id,
                    quote="Adults with cardiac disease",
                ),
            ],
        }
    )
    searched_queries: list[str] = []

    def negative_search(query: str) -> tuple[int, list[str], list[str]]:
        searched_queries.append(query)
        return (0, ["PubMed"], [])

    analysis = GapAgent().analyze(
        cards=cards,
        chunks=chunks,
        topic="cardiology",
        negative_search=negative_search,
    )

    assert len(analysis.gaps) == 1
    assert analysis.gaps[0].status == "verified"
    assert {item.quote for item in analysis.gaps[0].evidence} == {
        LIMITATION,
        paraphrase,
    }
    assert len(searched_queries) == 1
    assert f'"{LIMITATION}"' in searched_queries[0]
    assert f'"{paraphrase}"' in searched_queries[0]


def test_unrelated_limitations_are_not_merged_into_a_verified_gap() -> None:
    cards, chunks = _inputs()
    unrelated = "Recruitment was limited to tertiary hospitals."
    chunks[1] = chunks[1].model_copy(
        update={"text": f"Study 2. Adults with cardiac disease. {unrelated}"}
    )
    cards[1] = cards[1].model_copy(
        update={
            "limitations": [unrelated],
            "evidence": [
                FieldEvidence(
                    field="limitations",
                    chunk_id=chunks[1].chunk_id,
                    quote=unrelated,
                )
            ],
        }
    )
    analysis = GapAgent().analyze(
        cards=cards,
        chunks=chunks,
        topic="cardiology",
        negative_search=lambda query: (0, ["PubMed"], []),
    )

    assert len(analysis.gaps) == 2
    assert all(gap.status == "unverified" for gap in analysis.gaps)


def test_gap_stays_unverified_without_negative_search_or_with_search_hits() -> None:
    cards, chunks = _inputs()
    no_search = GapAgent().analyze(cards=cards, chunks=chunks, topic="cardiology")
    assert no_search.gaps[0].status == "unverified"
    with_hits = GapAgent().analyze(
        cards=cards,
        chunks=chunks,
        topic="cardiology",
        negative_search=lambda query: (3, ["PubMed"], []),
    )
    assert with_hits.gaps[0].status == "unverified"


def test_two_passages_from_same_article_do_not_count_as_two_studies() -> None:
    cards, chunks = _inputs()
    second = cards[1].model_copy(update={"article_id": cards[0].article_id})
    analysis = GapAgent().analyze(
        cards=[cards[0], second],
        chunks=chunks,
        topic="cardiology",
        negative_search=lambda query: (0, ["PubMed"], []),
    )
    assert analysis.gaps[0].status == "unverified"
    assert len(analysis.gaps[0].evidence) == 1


def test_candidate_thesis_and_same_cohort_publication_do_not_count_twice() -> None:
    setting_quote = "Hassan II Regional Hospital Center, Agadir"
    candidate_chunk = Chunk(
        chunk_id="candidate:thesis:page-10:1",
        article_id="candidate:thesis",
        section="page-10",
        text=f"{setting_quote}. {LIMITATION}",
    )
    publication_chunk = Chunk(
        chunk_id="pmid:43:abstract:1",
        article_id="pmid:43",
        section="abstract",
        text=f"{setting_quote}; 43 patients. {LIMITATION}",
    )
    candidate = ExtractionCard(
        article_id="candidate:thesis",
        sample_size=43,
        setting=setting_quote,
        limitations=[LIMITATION],
        evidence=[
            FieldEvidence(field="sample_size", chunk_id=candidate_chunk.chunk_id, quote="43"),
            FieldEvidence(field="setting", chunk_id=candidate_chunk.chunk_id, quote=setting_quote),
            FieldEvidence(field="limitations", chunk_id=candidate_chunk.chunk_id, quote=LIMITATION),
        ],
    )
    publication = ExtractionCard(
        article_id="pmid:43",
        sample_size=43,
        setting=setting_quote,
        limitations=[LIMITATION],
        evidence=[
            FieldEvidence(field="sample_size", chunk_id=publication_chunk.chunk_id, quote="43"),
            FieldEvidence(
                field="setting", chunk_id=publication_chunk.chunk_id, quote=setting_quote
            ),
            FieldEvidence(
                field="limitations", chunk_id=publication_chunk.chunk_id, quote=LIMITATION
            ),
        ],
    )
    analysis = GapAgent().analyze(
        cards=[candidate, publication],
        chunks=[candidate_chunk, publication_chunk],
        topic="cardiology",
        negative_search=lambda query: (0, ["PubMed"], []),
    )

    assert len(analysis.gaps) == 1
    assert analysis.gaps[0].status == "unverified"
    assert len(analysis.gaps[0].evidence) == 1


def test_real_thesis_epidemiology_gap_is_surfaced_and_searched_as_candidate() -> None:
    first = (
        "Il persiste un manque d’études épidémiologiques prospectives de grande envergure, "
        "spécifiquement dédiées à l’insuffisance cardiaque droite."
    )
    second = (
        "Les données concernant l’incidence, la prévalence et l’évolution naturelle de "
        "l’insuffisance cardiaque droite demeurent parcellaires."
    )
    chunk = Chunk(
        chunk_id="candidate:study:page-209:1",
        article_id="candidate:study",
        section="page-209",
        text=f"Candidate thesis in Morocco. Perspectives futures. {first} {second}",
    )
    card = ExtractionCard(
        article_id="candidate:study",
        future_work=[first, second],
        evidence=[
            FieldEvidence(field="future_work", chunk_id=chunk.chunk_id, quote=first),
            FieldEvidence(field="future_work", chunk_id=chunk.chunk_id, quote=second),
        ],
    )
    searched: list[str] = []

    def negative_search(query: str) -> NegativeSearchResult:
        searched.append(query)
        return NegativeSearchResult(
            sources=["PubMed", "Europe PMC", "OpenAlex"],
            source_counts={"PubMed": 0, "Europe PMC": 0, "OpenAlex": 0},
            complete=True,
        )

    analysis = GapAgent().analyze(
        cards=[card],
        chunks=[chunk],
        topic="right heart failure epidemiology",
        negative_search=negative_search,
    )

    assert len(analysis.gaps) == 1
    gap = analysis.gaps[0]
    assert gap.status == "unverified"
    assert len(gap.evidence) == 1
    assert gap.evidence[0].quote == first
    assert "Thesis-stated research gap candidate" in gap.description
    assert len(searched) == 1
    assert "incidence OR prevalence OR epidemiology OR natural history" in searched[0]
    assert "AND (Morocco OR Moroccan OR Maroc" not in searched[0]


def test_single_repeated_pattern_without_valid_quote_is_ignored() -> None:
    cards, chunks = _inputs()
    cards[0].evidence = []
    cards[1].evidence = []
    analysis = GapAgent().analyze(
        cards=cards,
        chunks=chunks,
        topic="cardiology",
        negative_search=lambda query: (0, ["PubMed"], []),
    )
    assert analysis.gaps == []
