"""Conservative gap candidates derived from repeated, source-backed study limitations."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from difflib import SequenceMatcher

from pydantic import Field, model_validator

from autoresearch.models import (
    Chunk,
    ContractModel,
    Evidence,
    ExtractionCard,
    Gap,
    GapScores,
    NegativeSearch,
)


class GapAnalysis(ContractModel):
    gaps: list[Gap] = Field(default_factory=list)
    distribution: dict[str, dict[str, int]] = Field(default_factory=dict)
    scope_note: str = (
        "Absence signals apply only to the databases, query, and time of the recorded search."
    )
    score_note: str = "Scores are heuristic prioritization aids, not validated clinical measures."


class NegativeSearchResult(ContractModel):
    source_counts: dict[str, int] = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)
    reviewed_records: int = Field(default=0, ge=0)
    lexical_candidates: list[str] = Field(default_factory=list)
    excluded_same_cohort: list[str] = Field(default_factory=list)
    complete: bool = False
    errors: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_direct_matches(cls, value: object) -> object:
        if isinstance(value, dict) and "direct_matches" in value:
            migrated = dict(value)
            legacy = migrated.pop("direct_matches")
            migrated.setdefault("lexical_candidates", legacy)
            return migrated
        return value

    @property
    def hits(self) -> int:
        return len(self.lexical_candidates)


NegativeSearchFn = Callable[[str], NegativeSearchResult | tuple[int, list[str], list[str]]]
_PARAPHRASE_THRESHOLD = 0.78


class GapAgent:
    """Find repeated explicit limitations; never infer a verified gap from one study."""

    def analyze(
        self,
        *,
        cards: list[ExtractionCard],
        chunks: list[Chunk],
        topic: str,
        negative_search: NegativeSearchFn | None = None,
    ) -> GapAnalysis:
        if not topic.strip():
            raise ValueError("topic must not be empty")
        chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
        distribution = _distribution(cards)
        geographic_terms = _candidate_geographic_terms(cards, chunks)
        candidate_publications = _candidate_publication_aliases(cards, chunks)
        statements: dict[str, list[tuple[str, Evidence]]] = defaultdict(list)
        display: dict[str, str] = {}
        variants: dict[str, set[str]] = defaultdict(set)
        for card in cards:
            if card.article_id in candidate_publications:
                continue
            for field_name in ("limitations", "future_work"):
                values = getattr(card, field_name)
                for value in values:
                    normalized = _normalize(value)
                    if not normalized:
                        continue
                    matching = [
                        item
                        for item in card.evidence
                        if item.field == field_name
                        and item.chunk_id in chunk_by_id
                        and item.quote in chunk_by_id[item.chunk_id].text
                        and (item.quote == value or item.quote in value or value in item.quote)
                    ]
                    if not matching:
                        matching = [
                            item
                            for item in card.evidence
                            if item.field == field_name
                            and item.chunk_id in chunk_by_id
                            and item.quote in chunk_by_id[item.chunk_id].text
                        ]
                    if not matching:
                        continue
                    field_evidence = matching[0]
                    source_chunk = chunk_by_id[field_evidence.chunk_id]
                    if source_chunk.article_id != card.article_id:
                        continue
                    if not _topic_relevant_statement(topic, source_chunk.text):
                        continue
                    key = _cluster_key(normalized, display)
                    if all(article_id != card.article_id for article_id, _ in statements[key]):
                        statements[key].append(
                            (
                                card.article_id,
                                Evidence(
                                    chunk_id=field_evidence.chunk_id,
                                    quote=field_evidence.quote,
                                ),
                            )
                        )
                        display.setdefault(key, value.strip())
                        variants[key].add(value.strip())

        # Preserve explicit candidate-thesis gap statements even when the LLM
        # extraction missed them or the candidate extraction card failed.
        for chunk in chunks:
            if not chunk.article_id.startswith("candidate:"):
                continue
            for quote in _explicit_candidate_gap_sentences(chunk.text):
                if not _topic_relevant_statement(topic, quote):
                    continue
                key = _cluster_key(_normalize(quote), display)
                if any(article_id == chunk.article_id for article_id, _ in statements[key]):
                    continue
                statements[key].append(
                    (
                        chunk.article_id,
                        Evidence(chunk_id=chunk.chunk_id, quote=quote),
                    )
                )
                display.setdefault(key, quote)
                variants[key].add(quote)

        gaps: list[Gap] = []
        for index, key in enumerate(sorted(statements), start=1):
            supporting_evidence = [item for _, item in statements[key]]
            query = _negative_query(key, variants[key], topic)
            candidate_supported = any(
                article_id.startswith("candidate:") for article_id, _ in statements[key]
            )
            candidate_statements = [
                evidence.quote
                for article_id, evidence in statements[key]
                if article_id.startswith("candidate:")
            ]
            gap_scope = _normalize(" ".join([key, *candidate_statements])).split()
            country_specific_statement = bool(
                set(gap_scope)
                & {
                    "morocco",
                    "moroccan",
                    "maroc",
                    "marocain",
                    "marocaine",
                    "national",
                    "nationale",
                    "nationaux",
                    "royaume",
                }
            )
            if geographic_terms and candidate_supported and country_specific_statement:
                query += " AND (" + " OR ".join(geographic_terms) + ")"
            search_required = len(supporting_evidence) >= 2 or _high_priority_candidate(
                key, variants[key]
            )
            search_executed = search_required and negative_search is not None
            search_result: NegativeSearchResult | None = None
            legacy_hits, databases, search_errors = (0, [], [])
            if search_executed and negative_search is not None:
                outcome = negative_search(query)
                if isinstance(outcome, NegativeSearchResult):
                    search_result = outcome
                    databases = outcome.sources
                    search_errors = outcome.errors
                else:
                    legacy_hits, databases, search_errors = outcome
            hits = search_result.hits if search_result is not None else legacy_hits
            if hits < 0:
                raise ValueError("negative search hit count must be non-negative")
            search_complete = (
                search_result.complete
                if search_result is not None
                else search_executed and not search_errors
            )
            negative = NegativeSearch(
                query=query,
                hits=hits,
                executed=search_executed,
                complete=search_complete,
                sources=databases,
                source_counts=(search_result.source_counts if search_result else {}),
                reviewed_records=(search_result.reviewed_records if search_result else 0),
                lexical_candidates=(search_result.lexical_candidates if search_result else []),
                excluded_same_cohort=(search_result.excluded_same_cohort if search_result else []),
                errors=search_errors,
                searched_at=datetime.now(UTC) if search_executed else None,
            )
            verified = len(supporting_evidence) >= 2 and negative.complete and hits == 0
            description_kind = (
                "Thesis-stated research gap candidate"
                if candidate_supported
                else "Repeated or lexically similar explicit limitation/future-work statement"
            )
            gaps.append(
                Gap(
                    id=f"gap-{index:03d}",
                    type="stated_limit",
                    description=(
                        f"{description_kind}: {display[key]} "
                        f"(supporting documents: {len(supporting_evidence)}; "
                        "screened databases: "
                        f"{', '.join(databases) if databases else 'not recorded'})."
                    ),
                    evidence=supporting_evidence,
                    negative_search=negative,
                    scores=GapScores(
                        novelty=1.0 if verified else 0.25,
                        feasibility=0.5,
                        impact=0.5,
                        evidence=min(len(supporting_evidence) / 4, 1.0),
                    ),
                    status="verified" if verified else "unverified",
                )
            )
        return GapAnalysis(gaps=gaps, distribution=distribution)


def _base_negative_query(key: str, variants: set[str], topic: str) -> str:
    normalized = _normalize(" ".join(variants))
    tokens = normalized.split()
    condition = _condition_query(topic)
    if key == "concept:insufficient-evidence-right-heart-treatment":
        return (
            '("right ventricular failure" OR "right-sided heart failure" OR '
            '"right heart failure" OR "insuffisance cardiaque droite") AND '
            "(treatment OR therapy OR intervention) AND "
            '("clinical trial" OR randomized OR randomised OR prospective)'
        )
    if any(token.startswith("multicent") for token in tokens) and any(
        token.startswith("standard") or token.startswith("diagnostic") for token in tokens
    ):
        return (
            f"{condition} AND "
            "(multicenter OR multicentre OR multicentric OR prospective) AND "
            '(standardized OR standardised OR "diagnostic criteria" OR definition)'
        )
    if any(token.startswith("registr") for token in tokens):
        return f"{condition} AND (registry OR register OR cohort OR prospective)"
    if any(token.startswith("multicent") for token in tokens):
        return (
            f"{condition} AND (multicenter OR multicentre OR multicentric OR prospective OR cohort)"
        )
    if any(
        token in tokens for token in ("imaging", "echocardiography", "imagerie", "echocardiography")
    ):
        return (
            f"{condition} AND (imaging OR echocardiography OR echocardiographic) AND "
            "(right ventricular function OR TAPSE OR strain OR hemodynamic)"
        )
    if any(
        token.startswith(("epidemiolog", "épidémiolog", "prospective"))
        or token in {"incidence", "prevalence", "prévalence", "population", "natural"}
        for token in tokens
    ):
        return (
            f"{condition} AND "
            "(prospective OR multicenter OR multicentre OR registry OR cohort) AND "
            "(incidence OR prevalence OR epidemiology OR natural history OR prognosis)"
        )
    if any(
        token in {"device", "devices", "assistance", "mechanical", "dispositifs"}
        or token.startswith("mécani")
        for token in tokens
    ):
        return (
            f"{condition} AND "
            "(right ventricular assist device OR RVAD OR mechanical circulatory support) AND "
            "(durable OR long-term OR biventricular)"
        )
    if any(token.startswith("pathophysi") or token.startswith("pathobiol") for token in tokens):
        return (
            f"{condition} AND "
            "(right ventricular pathophysiology OR pulmonary microvascular disease) AND "
            "(mechanism OR targeted therapy OR diagnostic strategy)"
        )
    if any(
        token == "income"
        or token.startswith("international")
        or token.startswith("collaboration")
        or token.startswith("rare")
        or token == "revenu"
        for token in tokens
    ):
        return (
            f"{condition} AND "
            '("low-income countries" OR "lower-middle-income countries" OR '
            '"developing countries" OR "resource-limited settings") AND '
            "(cohort OR registry OR epidemiology OR prevalence)"
        )
    return (
        f"{condition} AND (prospective OR cohort OR registry OR trial) AND "
        "(outcomes OR epidemiology OR management)"
    )


def _negative_query(key: str, variants: set[str], topic: str) -> str:
    query = _base_negative_query(key, variants, topic)
    phrases: list[str] = []
    for statement in sorted(variants):
        cleaned = re.sub(r'["()\[\]{}]+', " ", statement)
        cleaned = " ".join(cleaned.split())
        if len(cleaned) > 240:
            cleaned = cleaned[:240].rsplit(" ", 1)[0]
        if cleaned and cleaned not in phrases:
            phrases.append(cleaned)
        if len(phrases) == 5:
            break
    if not phrases:
        return query
    alternatives = " OR ".join(f'"{phrase}"' for phrase in phrases)
    closing_parenthesis = query.rfind(")")
    if closing_parenthesis < 0:
        return query
    return f"{query[:closing_parenthesis]} OR {alternatives}{query[closing_parenthesis:]}"


def _candidate_geographic_terms(cards: list[ExtractionCard], chunks: list[Chunk]) -> list[str]:
    candidate_cards = [card for card in cards if card.article_id.startswith("candidate:")]
    candidate_chunks = [chunk for chunk in chunks if chunk.article_id.startswith("candidate:")]
    extracted_country = next((card.country for card in candidate_cards if card.country), None)
    candidate_text = _normalize(" ".join(chunk.text for chunk in candidate_chunks))
    if extracted_country and _normalize(extracted_country) in {"morocco", "maroc"}:
        return ["Morocco", "Moroccan", "Maroc", "marocain", "marocaine"]
    if {"morocco", "moroccan", "maroc", "marocain", "marocaine"} & set(candidate_text.split()):
        return ["Morocco", "Moroccan", "Maroc", "marocain", "marocaine"]
    return [extracted_country] if extracted_country else []


def _candidate_publication_aliases(cards: list[ExtractionCard], chunks: list[Chunk]) -> set[str]:
    """Exclude a published report of the candidate cohort from independent gap support."""
    candidate_cards = [card for card in cards if card.article_id.startswith("candidate:")]
    if not candidate_cards:
        return set()
    text_by_id: dict[str, list[str]] = defaultdict(list)
    for chunk in chunks:
        text_by_id[chunk.article_id].append(chunk.text)
    aliases: set[str] = set()
    generic_location_terms = {
        "hospital",
        "hospitals",
        "centre",
        "center",
        "regional",
        "region",
        "service",
        "department",
        "cardiology",
        "cardiologie",
        "clinic",
        "clinical",
        "university",
        "medical",
        "unit",
        "in",
        "at",
        "the",
        "of",
        "de",
        "du",
        "la",
        "au",
    }
    for candidate in candidate_cards:
        if candidate.sample_size is None or not candidate.setting:
            continue
        candidate_location = {
            token
            for token in _normalize(candidate.setting).split()
            if token not in generic_location_terms and len(token) > 1
        }
        if len(candidate_location) < 2:
            continue
        for publication in cards:
            if publication.article_id.startswith("candidate:"):
                continue
            if publication.sample_size != candidate.sample_size:
                continue
            publication_text = " ".join(
                [publication.setting or "", *text_by_id.get(publication.article_id, [])]
            )
            publication_tokens = set(_normalize(publication_text).split())
            shared_location = candidate_location & publication_tokens
            if len(shared_location) >= 2:
                aliases.add(publication.article_id)
    return aliases


def _condition_query(topic: str) -> str:
    normalized = set(_normalize(topic).split())
    if normalized & {"right", "rv", "droite", "droit", "rhf", "icd"}:
        return (
            '("right heart failure" OR "right-sided heart failure" OR '
            '"right ventricular failure" OR "insuffisance cardiaque droite")'
        )
    return f'("{topic.strip()}")'


def _high_priority_candidate(key: str, variants: set[str]) -> bool:
    normalized = _normalize(" ".join([key, *variants]))
    tokens = normalized.split()
    return key == "concept:insufficient-evidence-right-heart-treatment" or any(
        token.startswith("multicent")
        or token.startswith("registr")
        or token.startswith(("epidemiolog", "épidémiolog", "prospective"))
        or token.startswith("standard")
        or token in {"income", "revenu", "incidence", "prevalence", "prévalence"}
        for token in tokens
    )


def query_groups(query: str) -> list[list[str]]:
    """Read the OR alternatives from the parenthesized concepts in a targeted query."""
    groups: list[list[str]] = []
    for raw_group in re.findall(r"\(([^()]*)\)", query):
        alternatives = [
            _normalize(term.strip().strip('"')) for term in _split_top_level_or(raw_group)
        ]
        alternatives = [term for term in alternatives if term]
        if alternatives:
            groups.append(alternatives)
    return groups


def _split_top_level_or(value: str) -> list[str]:
    alternatives: list[str] = []
    start = 0
    quoted = False
    index = 0
    while index < len(value):
        if value[index] == '"':
            quoted = not quoted
            index += 1
            continue
        if not quoted and value[index : index + 4].casefold() == " or ":
            alternatives.append(value[start:index])
            start = index + 4
            index += 4
            continue
        index += 1
    alternatives.append(value[start:])
    return alternatives


def query_for_source(query: str, source: str) -> str:
    """Keep the Boolean strategy intact and scope biomedical searches to title/abstract."""
    groups = query_groups(query)
    if source.casefold() == "pubmed":
        return " AND ".join(
            "(" + " OR ".join(f'"{term}"[Title/Abstract]' for term in group) + ")"
            for group in groups
        )
    if source.casefold() == "europe pmc":
        return " AND ".join(
            "(" + " OR ".join(f'(TITLE:"{term}" OR ABSTRACT:"{term}")' for term in group) + ")"
            for group in groups
        )
    return query


def record_matches_query(query: str, title: str, abstract: str | None) -> bool:
    """Screen a retrieved record against every concept group in the targeted query."""
    content = _normalize(f"{title} {abstract or ''}")
    groups = query_groups(query)
    return bool(groups) and all(
        any(alternative in content for alternative in alternatives) for alternatives in groups
    )


def _topic_relevant_statement(topic: str, source_text: str) -> bool:
    """Avoid attaching a gap from a different disease merely sharing heart-failure terms."""
    normalized_topic = _normalize(topic)
    if not ({"right", "rv", "droite", "droit"} & set(normalized_topic.split())):
        return True
    normalized_source = _normalize(source_text)
    markers = (
        "right ventricular",
        "right sided heart",
        "right heart",
        "rhf",
        "rv specific",
        "rv failure",
        "insuffisance cardiaque droite",
        "ventricule droit",
        "icd",
    )
    return any(marker in normalized_source for marker in markers)


def _explicit_candidate_gap_sentences(text: str) -> list[str]:
    """Return exact candidate-thesis sentences that state a research shortfall."""
    patterns = (
        re.compile(r"\bil persiste un manque\b"),
        re.compile(r"\bmanque d etudes\b"),
        re.compile(
            r"\bdonnees\b.{0,140}\b(?:demeurent|restent)\b.{0,30}"
            r"\b(?:limitees|parcellaires)\b"
        ),
        re.compile(r"\bbesoin evident de recherches supplementaires\b"),
        re.compile(r"\binsuffisamment exploree\b"),
        re.compile(r"\babsence d un programme national\b"),
        re.compile(r"\blimited evidence\b"),
        re.compile(r"\bfew (?:prospective )?studies\b"),
        re.compile(r"\bfurther research is needed\b"),
    )
    statements: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        quote = sentence.strip(" \t•–-")
        if len(quote) < 30:
            continue
        normalized = _normalize_gap_text(quote)
        if any(pattern.search(normalized) for pattern in patterns):
            statements.append(quote)
    return statements


def _normalize_gap_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    unaccented = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(re.findall(r"[a-z0-9]+", unaccented))


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[\w]+", normalized, flags=re.UNICODE))


def _cluster_key(candidate: str, representatives: dict[str, str]) -> str:
    concept = _domain_gap_cluster(candidate)
    if concept is not None:
        return concept
    scored = [
        (_statement_similarity(candidate, representative), key)
        for key, representative in representatives.items()
    ]
    if not scored:
        return candidate
    score, key = max(scored, key=lambda item: (item[0], item[1]))
    return key if score >= _PARAPHRASE_THRESHOLD else candidate


def _domain_gap_cluster(statement: str) -> str | None:
    """Group common, explicit right-heart treatment and epidemiology gaps."""
    tokens = set(statement.split())
    right_heart = bool(tokens & {"rv", "rhf", "icd", "right", "droite", "droit", "ventricular"})
    treatment = bool(
        tokens
        & {
            "treatment",
            "treatments",
            "therapy",
            "therapies",
            "intervention",
            "interventions",
            "pharmacological",
            "mechanical",
        }
    )
    evidence_uncertainty = bool(
        tokens & {"evidence", "investigated", "uncertainty", "inadequacy", "conclusive"}
    )
    if right_heart and treatment and evidence_uncertainty:
        return "concept:insufficient-evidence-right-heart-treatment"
    epidemiology = any(
        token.startswith(("epidemiolog", "épidémiolog")) for token in tokens
    ) or bool(tokens & {"incidence", "prevalence", "natural", "parcellaires", "prospective"})
    evidence_shortfall = bool(
        tokens
        & {
            "lack",
            "missing",
            "limited",
            "parcellaires",
            "fragmented",
            "insufficient",
            "manque",
            "rares",
            "need",
            "besoin",
            "recherches",
            "supplémentaires",
            "supplementaires",
            "limitée",
            "limitées",
            "limitee",
            "limitees",
        }
    )
    if right_heart and epidemiology and evidence_shortfall:
        return "concept:limited-right-heart-epidemiology"
    return None


def _statement_similarity(left: str, right: str) -> float:
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    shared = left_tokens & right_tokens
    if len(left_tokens) < 3 or len(right_tokens) < 3 or len(shared) < 2:
        return 0.0
    jaccard = len(shared) / len(left_tokens | right_tokens)
    sequence_ratio = SequenceMatcher(None, left, right, autojunk=False).ratio()
    return max(jaccard, sequence_ratio)


def _distribution(cards: list[ExtractionCard]) -> dict[str, dict[str, int]]:
    mapping = {
        "population": "population",
        "intervention": "intervention",
        "outcomes": "outcomes",
        "country": "country",
        "setting": "setting",
        "sex_distribution": "sex_distribution",
        "age_range": "age_range",
    }
    result: dict[str, dict[str, int]] = {}
    for dimension, field_name in mapping.items():
        counts = Counter(
            _normalize(value)
            for card in cards
            if isinstance((value := getattr(card, field_name)), str) and value.strip()
        )
        result[dimension] = dict(sorted(counts.items()))
    return result
