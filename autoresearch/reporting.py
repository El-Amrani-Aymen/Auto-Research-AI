"""Export a research run as Markdown, Word, PDF, JSON, and BibTeX."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from autoresearch.models import Article, Gap, GapResearchContext
from autoresearch.workflow import ResearchRunResult


def export_research_run(result: ResearchRunResult, output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "json": output_dir / "result.json",
        "markdown": output_dir / "report.md",
        "word": output_dir / "report.docx",
        "pdf": output_dir / "report.pdf",
        "bibtex": output_dir / "references.bib",
    }
    files["json"].write_text(
        json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    files["markdown"].write_text(result.report_markdown, encoding="utf-8")
    files["bibtex"].write_text(_make_bibtex(result), encoding="utf-8")
    _write_docx(result.report_markdown, files["word"])
    _write_pdf(result.report_markdown, files["pdf"])
    return files


def gap_title(gap: Gap) -> str:
    """Return a short, plain-language heading without changing the gap claim."""
    return {
        "population": "Population à mieux étudier",
        "method": "Méthode à approfondir",
        "geography": "Contexte géographique à documenter",
        "contradiction": "Résultats à comparer",
        "stated_limit": "Limite de recherche à examiner",
        "temporal": "Évolution dans le temps à étudier",
    }[gap.type]


def gap_claim_text(gap: Gap) -> str:
    """Remove pipeline labels and counts from the gap wording."""
    claim = _plain_markdown(gap.description)
    prefixes = (
        "Thesis-stated research gap candidate: ",
        "Repeated or lexically similar explicit limitation/future-work statement: ",
    )
    for prefix in prefixes:
        if claim.startswith(prefix):
            claim = claim.removeprefix(prefix)
            break
    claim = claim.partition(" (supporting documents:")[0].strip()
    return re.sub(r"(?<=[A-Za-zÀ-ÖØ-öø-ÿ])-\s+(?=[a-zà-öø-ÿ])", "", claim)


def gap_choice_label(gap: Gap, index: int) -> str:
    """Create a readable selection label that omits internal gap identifiers."""
    claim = gap_claim_text(gap)
    if len(claim) > 72:
        claim = claim[:69].rstrip() + "…"
    return f"Piste {index} — {gap_title(gap)} : {claim}"


def gap_explanation(gap: Gap) -> str:
    """Explain what the evidence category means, without adding study findings."""
    return {
        "population": (
            "Les documents signalent une population qui mérite d’être mieux étudiée. "
            "Cette piste doit être comparée aux études retrouvées avant de conclure à un manque."
        ),
        "method": (
            "Les documents mentionnent une limite liée à la méthode. "
            "Il faut confronter cette remarque aux travaux retrouvés avant d’en faire un sujet."
        ),
        "geography": (
            "Les documents font apparaître une question liée au contexte géographique. "
            "Les études disponibles doivent être examinées avant de conclure à un manque local."
        ),
        "contradiction": (
            "Les documents font apparaître des constats qui méritent d’être comparés. "
            "Une lecture des études sources est nécessaire avant d’interpréter cette différence."
        ),
        "stated_limit": (
            "Une limite ou une piste future est explicitement mentionnée dans les documents. "
            "C’est un point à examiner, mais cela ne prouve pas à lui seul "
            "qu’aucune étude similaire n’existe."
        ),
        "temporal": (
            "Les documents soulèvent une question liée à l’évolution dans le temps. "
            "Il faut vérifier les travaux plus récents avant de retenir cette piste."
        ),
    }[gap.type]


def gap_status_reason(gap: Gap) -> str:
    """Explain the recorded search state while preserving the model's status."""
    if gap.status == "verified":
        return (
            "Vérifié par les contrôles automatiques : au moins deux preuves et une recherche "
            "enregistrée comme complète sans résultat apparenté. Cela ne remplace pas "
            "une validation scientifique indépendante."
        )
    search = gap.negative_search
    if search.errors:
        return (
            "À confirmer : la recherche a rencontré une erreur et son résultat peut être incomplet."
        )
    if not search.executed:
        return "À confirmer : la recherche bibliographique de confirmation n’a pas été exécutée."
    if search.hits:
        return (
            f"À confirmer : {search.hits} résultat(s) apparenté(s) ont été repérés "
            "et doivent être examinés."
        )
    if not search.complete:
        return (
            "À confirmer : la recherche n’est pas complète ; "
            "l’absence de résultat ne peut pas être conclue."
        )
    return "À confirmer : les critères automatiques de vérification ne sont pas tous réunis."


def evidence_source_label(result: ResearchRunResult, chunk_id: str) -> str:
    """Map an evidence chunk to human-readable source metadata and a page/section."""
    source = _source_metadata(result, chunk_id)
    if source is None:
        title = "Source dont les métadonnées ne sont pas disponibles"
    else:
        _source_id, title, authors, year, _container, _doi, _url = source
        author_text = (
            authors[0] if len(authors) == 1 else (f"{authors[0]} et al." if authors else "")
        )
        year_text = f" ({year})" if year else ""
        title = f"{title}{year_text} — {author_text}" if author_text else f"{title}{year_text}"
    page_match = re.search(r"(?:^|:)page-(\d+)(?::|$)", chunk_id)
    if page_match:
        return f"{title} · p. {page_match.group(1)}"
    if ":abstract:" in chunk_id or ":abstract" in chunk_id:
        return f"{title} · résumé"
    return title


def gap_origin_label(result: ResearchRunResult, gap: Gap) -> str:
    """Describe whether the stored evidence comes from the candidate or other documents."""
    if not gap.evidence:
        return "Origine indéterminée : aucune preuve n’est reliée à cette piste."

    candidate_found = False
    other_found = False
    unknown_found = False
    for evidence in gap.evidence:
        source = _source_metadata(result, evidence.chunk_id)
        if source is None:
            unknown_found = True
        elif source[0] == result.candidate_thesis.thesis_id:
            candidate_found = True
        else:
            other_found = True

    if candidate_found and other_found:
        label = "Thèse candidate et autres documents"
    elif candidate_found:
        label = "Thèse candidate"
    elif other_found:
        label = "Autres documents"
    else:
        label = "Origine indéterminée"

    if unknown_found:
        label += " ; une preuve n’est pas identifiée"
    return label


def evidence_source_reference(result: ResearchRunResult, chunk_id: str) -> str:
    """Return only bibliographic fields present in the stored run result."""
    source = _source_metadata(result, chunk_id)
    if source is None:
        return evidence_source_label(result, chunk_id)
    source_id, title, authors, year, container, doi, url = source
    parts = [title]
    if authors:
        parts.append(", ".join(authors))
    if year:
        parts.append(str(year))
    if source_id == result.candidate_thesis.thesis_id:
        parts.append("Thèse candidate (PDF fourni)")
    elif container and container != "user-upload":
        parts.append(container)
    if doi:
        parts.append(f"Identifiant : {doi}")
    if url:
        parts.append(str(url))
    return ". ".join(parts) + "."


def _source_metadata(
    result: ResearchRunResult, chunk_id: str
) -> tuple[str, str, list[str], int | None, str | None, str | None, str | None] | None:
    sources: list[tuple[str, str, list[str], int | None, str | None, str | None, str | None]] = []
    candidate = result.candidate_thesis
    sources.append(
        (
            candidate.thesis_id,
            candidate.title,
            candidate.authors,
            candidate.year,
            candidate.repository,
            candidate.doi,
            str(candidate.record_url) if candidate.record_url else None,
        )
    )
    for thesis in result.prior_theses:
        sources.append(
            (
                thesis.thesis_id,
                thesis.title,
                thesis.authors,
                thesis.year,
                thesis.repository,
                thesis.doi,
                str(thesis.record_url) if thesis.record_url else None,
            )
        )
    for ranked in result.corpus.articles:
        article = ranked.article
        sources.append(
            (
                article.id,
                article.title,
                article.authors,
                article.year,
                article.journal,
                article.doi or (f"PMID {article.pmid}" if article.pmid else None),
                str(article.open_access_url) if article.open_access_url else None,
            )
        )
    sources.sort(key=lambda item: len(item[0]), reverse=True)
    return next(
        (
            source
            for source in sources
            if chunk_id == source[0] or chunk_id.startswith(source[0] + ":")
        ),
        None,
    )


def write_selected_gap_pdf(
    result: ResearchRunResult,
    gap_id: str,
    path: Path,
    *,
    research_context: GapResearchContext | None = None,
) -> Path:
    """Create a paginated, evidence-grounded report focused on one selected gap."""
    gap = next((candidate for candidate in result.gaps.gaps if candidate.id == gap_id), None)
    if gap is None:
        raise ValueError("The selected gap is not part of this research run")
    path.parent.mkdir(parents=True, exist_ok=True)
    regular_font, bold_font = _register_font()
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ARBody",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=10,
            leading=15,
            textColor=colors.HexColor("#23384b"),
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARHeading",
            parent=styles["Heading1"],
            fontName=bold_font,
            fontSize=17,
            leading=22,
            textColor=colors.HexColor("#126c87"),
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARSubheading",
            parent=styles["Heading2"],
            fontName=bold_font,
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#173247"),
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARCover",
            parent=styles["Title"],
            fontName=bold_font,
            fontSize=26,
            leading=33,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#102b45"),
            spaceAfter=16,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARQuote",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=9.5,
            leading=14,
            leftIndent=12,
            borderColor=colors.HexColor("#9bcbd1"),
            borderWidth=0,
            textColor=colors.HexColor("#425a6c"),
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARSmall",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#425a6c"),
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ARReference",
            parent=styles["BodyText"],
            fontName=regular_font,
            fontSize=7.5,
            leading=9,
            textColor=colors.HexColor("#425a6c"),
            spaceAfter=2,
        )
    )

    story: list[object] = [
        Spacer(1, 35 * mm),
        Paragraph("AutoResearch", styles["ARSubheading"]),
        Spacer(1, 14 * mm),
        Paragraph("Rapport détaillé de recherche", styles["ARCover"]),
        Paragraph(escape(gap_title(gap)), styles["ARHeading"]),
        Spacer(1, 8 * mm),
        Paragraph(
            f"<b>Thèse candidate</b><br/>{escape(result.candidate_thesis.title)}", styles["ARBody"]
        ),
        Paragraph(f"<b>Sujet étudié</b><br/>{escape(result.topic)}", styles["ARBody"]),
        Paragraph(f"<b>Statut</b><br/>{escape(gap_status_reason(gap))}", styles["ARBody"]),
        Spacer(1, 12 * mm),
        Paragraph(f"Généré le {datetime.now(UTC).strftime('%d/%m/%Y')}", styles["ARBody"]),
        PageBreak(),
    ]
    story.extend(
        [
            Paragraph("Résumé", styles["ARHeading"]),
            Paragraph(escape(gap_explanation(gap)), styles["ARBody"]),
            Paragraph("Sujet et méthode de recherche", styles["ARHeading"]),
            Paragraph(f"<b>Sujet :</b> {escape(result.topic)}", styles["ARBody"]),
        ]
    )
    if result.query_plan is not None:
        keywords = ", ".join(result.query_plan.keywords) or "non précisés"
        mesh_labels = ", ".join(term.label for term in result.query_plan.mesh_terms)
        story.append(
            Paragraph(
                f"<b>Mots-clés :</b> {escape(keywords)}",
                styles["ARSmall"],
            )
        )
        story.append(
            Paragraph(
                f"<b>MeSH :</b> {escape(mesh_labels or 'aucun terme validé')}",
                styles["ARSmall"],
            )
        )
        story.append(
            Paragraph(
                f"<b>Filtres :</b> depuis {result.query_plan.year_from}, "
                f"langues {escape(', '.join(result.query_plan.languages))}. "
                f"{result.query_plan.result_count} résultat(s) à la préparation.",
                styles["ARBody"],
            )
        )
    else:
        story.append(
            Paragraph(
                "Aucun plan PubMed approuvé n’est associé à cette analyse. "
                "La revue s’appuie sur les sources "
                "effectivement présentes dans le résultat enregistré.",
                styles["ARBody"],
            )
        )
    story.extend(
        [
            Paragraph(f"Gap choisi — {escape(gap_title(gap))}", styles["ARHeading"]),
            Paragraph(
                f"<b>Formulation extraite :</b> {escape(gap_claim_text(gap))}",
                styles["ARBody"],
            ),
            Paragraph(escape(gap_status_reason(gap)), styles["ARBody"]),
            Paragraph("Preuves et citations", styles["ARHeading"]),
        ]
    )
    reference_keys: dict[str, int] = {}
    for evidence in gap.evidence:
        reference_keys.setdefault(evidence.chunk_id, len(reference_keys) + 1)
        source_label = evidence_source_label(result, evidence.chunk_id)
        number = reference_keys[evidence.chunk_id]
        story.append(
            KeepTogether(
                [
                    Paragraph(f"<b>[{number}] {escape(source_label)}</b>", styles["ARSubheading"]),
                    Paragraph(f"“{escape(_plain_markdown(evidence.quote))}”", styles["ARQuote"]),
                ]
            )
        )
    if not gap.evidence:
        story.append(
            Paragraph("Aucune citation exploitable n’est associée à cette piste.", styles["ARBody"])
        )

    story.append(Paragraph("Travaux existants", styles["ARHeading"]))
    if gap.evidence:
        story.append(
            Paragraph(
                "Les sources citées formulent cette piste ; elles ne démontrent pas "
                "qu’aucune étude similaire n’existe.",
                styles["ARBody"],
            )
        )
    else:
        story.append(
            Paragraph(
                "Aucune source reliée à cette piste n’est disponible dans le résultat.",
                styles["ARBody"],
            )
        )

    story.append(Paragraph("Question PICO", styles["ARHeading"]))
    matching_proposal = next(
        (proposal for proposal in result.proposals.proposals if proposal.gap_id == gap.id), None
    )
    if gap.status != "verified":
        story.append(
            Paragraph(
                "La PICO n’est pas proposée tant que cette piste reste à confirmer.",
                styles["ARBody"],
            )
        )
    elif matching_proposal is None:
        story.append(
            Paragraph(
                "Aucune question PICO n’a été générée pour ce gap dans les résultats enregistrés.",
                styles["ARBody"],
            )
        )
    else:
        for label, value in (
            ("Population", matching_proposal.pico.p),
            ("Intervention / exposition", matching_proposal.pico.i),
            ("Comparaison", matching_proposal.pico.c),
            ("Résultat", matching_proposal.pico.o),
        ):
            story.append(
                Paragraph(f"<b>{label} :</b> {escape(value or 'Non précisé')}", styles["ARBody"])
            )

    story.extend(
        [
            Paragraph("Limites", styles["ARHeading"]),
            Paragraph(
                "La recherche est limitée aux bases, à la requête et à la date enregistrées. "
                "Une recherche sans résultat ne prouve pas une absence universelle et ne "
                "remplace pas une expertise. Ce rapport n’est pas un conseil clinique.",
                styles["ARBody"],
            ),
            Paragraph("Références", styles["ARHeading"]),
        ]
    )
    used_ids = list(reference_keys)
    for chunk_id in used_ids:
        number = reference_keys[chunk_id]
        reference = evidence_source_reference(result, chunk_id)
        story.append(Paragraph(f"[{number}] {escape(reference)}", styles["ARBody"]))
    if not used_ids:
        story.append(
            Paragraph("Aucune référence exploitable n’a été associée à ce gap.", styles["ARBody"])
        )

    _append_detailed_gap_sections(story, styles, result, gap, research_context)
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", color=colors.HexColor("#d7e3eb")))
    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=19 * mm,
        bottomMargin=20 * mm,
        title=f"Rapport détaillé — {gap_title(gap)}",
        author="AutoResearch",
    )
    document.build(story, onFirstPage=_draw_page_number, onLaterPages=_draw_page_number)
    return path


def _append_detailed_gap_sections(
    story: list[object],
    styles: Any,
    result: ResearchRunResult,
    gap: Gap,
    research_context: GapResearchContext | None,
) -> None:
    """Add a source-grounded research dossier for the selected gap."""

    def start_section(
        title: str, note: str | None = None, *, new_page: bool = True
    ) -> None:
        if new_page:
            story.append(PageBreak())
        story.append(Paragraph(escape(title), styles["ARHeading"]))
        if note:
            story.append(Paragraph(escape(note), styles["ARBody"]))

    candidate_cards = [
        card
        for card in result.extraction_cards
        if card.article_id == result.candidate_thesis.thesis_id
    ]
    start_section(
        "Contexte de la thèse candidate",
        "Les informations ci-dessous proviennent des champs extraits pendant le run. "
        "Chaque champ est accompagné de sa citation et de sa page enregistrées ; "
        "un champ absent n’est pas complété par supposition.",
    )
    story.append(
        Paragraph(f"<b>Titre :</b> {escape(result.candidate_thesis.title)}", styles["ARBody"])
    )
    if candidate_cards:
        card = candidate_cards[0]
        for label, field_name, value in (
            ("Objectif extrait", "objective", card.objective),
            ("Population extraite", "population", card.population),
            (
                "Effectif extrait",
                "sample_size",
                str(card.sample_size) if card.sample_size else None,
            ),
            ("Pays extrait", "country", card.country),
            ("Cadre extrait", "setting", card.setting),
        ):
            story.append(
                Paragraph(
                    f"<b>{escape(label)} :</b> {escape(value or 'non renseigné dans ce run')}",
                    styles["ARBody"],
                )
            )
            for item in [e for e in card.evidence if e.field == field_name][:1]:
                story.append(
                    Paragraph(
                        f"<b>Preuve :</b> "
                        f"{escape(evidence_source_label(result, item.chunk_id))}<br/>"
                        f"« {escape(item.quote)} »",
                        styles["ARQuote"],
                    )
                )
    else:
        story.append(
            Paragraph(
                "Aucune fiche d’extraction de la thèse candidate n’est enregistrée.",
                styles["ARBody"],
            )
        )

    start_section(
        "Autres pistes extraites de la thèse",
        "Ces citations donnent le contexte thématique autour du gap choisi. "
        "Elles ne sont pas des lacunes confirmées par une revue exhaustive.",
        new_page=False,
    )
    future_work = [
        evidence
        for card in candidate_cards
        for evidence in card.evidence
        if evidence.field == "future_work"
    ]
    if future_work:
        for item in future_work:
            story.append(
                Paragraph(
                    f"<b>{escape(evidence_source_label(result, item.chunk_id))}</b><br/>"
                    f"« {escape(item.quote)} »",
                    styles["ARQuote"],
                )
            )
    else:
        story.append(
            Paragraph("Aucune autre piste future n’est enregistrée dans ce run.", styles["ARBody"])
        )

    start_section(
        "Méthode et recherche enregistrée",
        "Les comptes indiquent ce que les connecteurs ont retourné. Ils ne représentent "
        "pas une validation manuelle de la pertinence.",
    )
    if result.query_plan is not None:
        plan = result.query_plan
        story.extend(
            [
                Paragraph(
                    f"<b>Recherche initiale :</b> {plan.result_count} résultats PubMed ; "
                    f"période depuis {plan.year_from} ; langues "
                    f"{escape(', '.join(plan.languages) or 'non précisées')}.",
                    styles["ARBody"],
                ),
                Paragraph(
                    f"<b>Mots-clés :</b> {escape('; '.join(plan.keywords) or 'non enregistrés')}",
                    styles["ARSmall"],
                ),
                Paragraph(
                    "<b>MeSH :</b> "
                    + escape("; ".join(term.label for term in plan.mesh_terms) or "aucun"),
                    styles["ARSmall"],
                ),
            ]
        )
    negative = gap.negative_search
    story.extend(
        [
            Paragraph(
                f"<b>Requête de confirmation enregistrée :</b> {escape(negative.query)}",
                styles["ARSmall"],
            ),
            Paragraph(
                f"Exécutée : {'oui' if negative.executed else 'non'} ; "
                f"complète : {'oui' if negative.complete else 'non'} ; "
                f"correspondances : {negative.hits} ; notices comptées par le pipeline : "
                f"{negative.reviewed_records} ; sources : "
                f"{escape(', '.join(negative.sources) or 'aucune')}.",
                styles["ARBody"],
            ),
        ]
    )
    if negative.source_counts:
        story.append(
            Paragraph(
                "<b>Comptes par source :</b> "
                + escape(
                    "; ".join(
                        f"{name} : {count}" for name, count in negative.source_counts.items()
                    )
                ),
                styles["ARBody"],
            )
        )
    for candidate in negative.lexical_candidates[:10]:
        story.append(Paragraph(f"• {escape(candidate)}", styles["ARSmall"]))

    corpus_articles = [item.article for item in result.corpus.articles]
    _append_article_section(
        story,
        styles,
        "Corpus initial — articles 1 à 4",
        corpus_articles[:4],
        "Ces notices appartiennent au corpus général du run ; leur présence ne signifie "
        "pas qu’elles répondent directement au gap choisi.",
    )
    _append_article_section(
        story,
        styles,
        "Corpus initial — articles 5 à 8",
        corpus_articles[4:8],
        "Les extraits sont limités à 20 mots par notice. Les références complètes suivent.",
    )

    additional = research_context.articles if research_context is not None else []
    start_section(
        "Recherche complémentaire pour le gap choisi",
        "Une requête ciblée est associée à cette génération à partir de PubMed, Europe PMC "
        "et OpenAlex. Les notices sont des résultats automatiques, pas des jugements "
        "manuels de couverture.",
    )
    if research_context is None:
        story.append(
            Paragraph("Aucun contexte complémentaire n’a été fourni.", styles["ARBody"])
        )
    else:
        story.append(
            Paragraph(
                f"<b>Date :</b> {escape(research_context.searched_at.isoformat())}<br/>"
                f"<b>Requête :</b> {escape(research_context.query)}",
                styles["ARSmall"],
            )
        )
        story.append(
            Paragraph(
                "<b>Résultats annoncés par source :</b> "
                + escape(
                    "; ".join(
                        f"{name} : {count}"
                        for name, count in research_context.source_counts.items()
                    )
                    or "aucun compte disponible"
                ),
                styles["ARBody"],
            )
        )
        story.append(
            Paragraph(
                "<b>Notices récupérées :</b> "
                + escape(
                    "; ".join(
                        f"{name} : {count}"
                        for name, count in research_context.fetched_counts.items()
                    )
                    or str(len(additional))
                ),
                styles["ARBody"],
            )
        )
        if research_context.errors:
            story.append(
                Paragraph(
                    "<b>Sources indisponibles :</b> "
                    + escape(" ; ".join(research_context.errors)),
                    styles["ARBody"],
                )
            )
    _append_article_cards(story, styles, additional[:5], start_number=1)

    _append_article_section(
        story,
        styles,
        "Notices complémentaires — suite",
        additional[5:10],
        "Une notice trouvée par mots-clés peut être proche sans traiter la même population "
        "ou la même question.",
    )
    if not additional:
        for candidate in negative.lexical_candidates[10:20]:
            story.append(Paragraph(f"• {escape(candidate)}", styles["ARSmall"]))

    start_section(
        "Lecture des travaux repérés",
        "Cette comparaison décrit les métadonnées et les champs extraits. Elle ne conclut "
        "pas à l’absence universelle d’études.",
    )
    for article_record in [*corpus_articles, *additional][:12]:
        extraction = next(
            (
                card
                for card in result.extraction_cards
                if card.article_id == article_record.id
            ),
            None,
        )
        description = (
            f"<b>{escape(article_record.title)}</b> "
            f"({article_record.year or 'année absente'}). "
            f"Source : {escape(article_record.source)} ; revue : "
            f"{escape(article_record.journal or 'non indiquée')}. "
        )
        if extraction is None:
            description += "Aucune fiche d’extraction analytique n’est disponible dans ce run."
        else:
            fields = []
            if extraction.objective:
                fields.append("objectif extrait")
            if extraction.population:
                fields.append("population extraite")
            if extraction.sample_size:
                fields.append(f"effectif extrait : {extraction.sample_size}")
            if extraction.limitations:
                fields.append("limites extraites")
            if extraction.future_work:
                fields.append("pistes futures extraites")
            description += "Champs enregistrés : " + escape(", ".join(fields) or "aucun") + "."
        story.append(Paragraph(description, styles["ARBody"]))

    start_section(
        "Questions à examiner avant de retenir le gap",
        "Les questions suivantes reprennent les dimensions de la phrase extraite. "
        "Elles sont des axes de vérification, pas des conclusions ni une PICO validée.",
    )
    questions = [
        "La population est-elle générale ou sélectionnée par une maladie "
        "ou un service hospitalier ?",
        "Quelle définition diagnostique de l’insuffisance cardiaque droite est utilisée ?",
        "Les études portent-elles sur l’insuffisance cardiaque clinique ou seulement "
        "sur la dysfonction ventriculaire droite ?",
        "Les travaux sont-ils prospectifs et multicentriques, avec des critères comparables ?",
        "Les articles mesurent-ils incidence, prévalence, facteurs de risque et évolution ?",
        "Les registres existants identifient-ils spécifiquement les cas "
        "d’insuffisance cardiaque droite ?",
    ]
    for question in questions:
        story.append(Paragraph(f"• {escape(question)}", styles["ARBody"]))
    story.append(
        Paragraph(
            "<b>Question PICO :</b> elle reste omise car le gap est à confirmer. "
            "Ces axes ne la remplacent pas.",
            styles["ARBody"],
        )
    )

    start_section(
        "Limites et références détaillées",
        "Ce rapport n’est pas un conseil clinique. Un encadrant ou un spécialiste doit "
        "examiner les notices avant de conclure qu’une lacune est réelle.",
    )
    story.append(
        Paragraph(
            "La recherche dépend des mots-clés, de l’indexation et des bases interrogées. "
            "Une requête sans résultat ne démontre pas qu’aucune étude existe. Les résultats "
            "complémentaires restent à trier ; ils n’ont pas été évalués manuellement.",
            styles["ARBody"],
        )
    )
    references = [evidence_source_reference(result, evidence.chunk_id) for evidence in gap.evidence]
    references.extend(
        evidence_source_reference(result, item.chunk_id) for item in future_work
    )
    references.extend(_article_reference(item) for item in corpus_articles)
    references.extend(_article_reference(item) for item in additional)
    for number, reference in enumerate(dict.fromkeys(references), 1):
        story.append(Paragraph(f"[{number}] {escape(reference)}", styles["ARReference"]))


def _append_article_section(
    story: list[object], styles: Any, title: str, articles: list[Article], note: str
) -> None:
    story.extend(
        [
            PageBreak(),
            Paragraph(escape(title), styles["ARHeading"]),
            Paragraph(escape(note), styles["ARBody"]),
        ]
    )
    if articles:
        _append_article_cards(story, styles, articles, start_number=1)
    else:
        story.append(
            Paragraph(
                "Aucune notice n’est disponible dans cette partie du résultat.",
                styles["ARBody"],
            )
        )


def _append_article_cards(
    story: list[object], styles: Any, articles: list[Article], *, start_number: int
) -> None:
    for offset, article in enumerate(articles):
        story.append(
            Paragraph(
                f"<b>[{start_number + offset}] {escape(article.title)}</b>",
                styles["ARSubheading"],
            )
        )
        story.append(
            Paragraph(
                f"{escape(', '.join(article.authors[:4]) or 'Auteurs non enregistrés')} "
                f"({article.year or 'année absente'}). "
                f"{escape(article.journal or 'revue non indiquée')}. "
                f"PMID : {escape(article.pmid or 'absent')} ; "
                f"DOI : {escape(article.doi or 'absent')}.",
                styles["ARSmall"],
            )
        )
        if article.abstract:
            story.append(
                Paragraph(
                    f"<b>Extrait bref du résumé (20 mots maximum) :</b> "
                    f"« {escape(_short_abstract_excerpt(article.abstract))} »",
                    styles["ARSmall"],
                )
            )
        else:
            story.append(
                Paragraph("Résumé non disponible dans le résultat enregistré.", styles["ARSmall"])
            )


def _short_abstract_excerpt(abstract: str) -> str:
    words = abstract.split()
    excerpt = " ".join(words[:20])
    return excerpt + ("…" if len(words) > 20 else "")


def _article_reference(article: Article) -> str:
    details = [article.title]
    if article.authors:
        details.append(", ".join(article.authors))
    if article.year:
        details.append(str(article.year))
    if article.journal:
        details.append(article.journal)
    if article.doi:
        details.append(f"DOI: {article.doi}")
    if article.pmid:
        details.append(f"PMID: {article.pmid}")
    if article.open_access_url:
        details.append(str(article.open_access_url))
    return ". ".join(details) + "."


def _draw_page_number(canvas: Any, _document: object) -> None:
    """Draw a page number in the footer on every PDF page."""
    canvas.saveState()
    canvas.setFont("AutoResearchSans", 8)
    canvas.setFillColor(colors.HexColor("#687b8d"))
    canvas.drawRightString(A4[0] - 20 * mm, 11 * mm, f"Page {canvas.getPageNumber()}")
    canvas.restoreState()


def _make_bibtex(result: ResearchRunResult) -> str:
    entries: list[str] = []
    for article in result.corpus.articles:
        record = article.article
        article_fields: dict[str, str | int | None] = {
            "title": record.title,
            "year": record.year,
        }
        if record.authors:
            article_fields["author"] = " and ".join(record.authors)
        if record.journal:
            article_fields["journal"] = record.journal
        if record.doi:
            article_fields["doi"] = record.doi
        if record.pmid:
            article_fields["pmid"] = record.pmid
        entries.append(_bib_entry("article", record.id, article_fields))
    theses = [result.candidate_thesis, *result.prior_theses]
    for thesis in theses:
        thesis_fields: dict[str, str | int | None] = {
            "title": thesis.title,
            "year": thesis.year,
            "school": thesis.repository,
            "url": str(thesis.record_url) if thesis.record_url else None,
            "doi": thesis.doi,
        }
        if thesis.authors:
            thesis_fields["author"] = " and ".join(thesis.authors)
        entries.append(_bib_entry("phdthesis", thesis.thesis_id, thesis_fields))
    return "\n\n".join(entries) + ("\n" if entries else "")


def _bib_entry(kind: str, identifier: str, fields: dict[str, str | int | None]) -> str:
    key = re.sub(r"[^A-Za-z0-9:_-]+", "_", identifier)
    body = [
        f"  {name} = {{{_bib_escape(str(value))}}},"
        for name, value in fields.items()
        if value is not None and str(value).strip()
    ]
    if body:
        body[-1] = body[-1].removesuffix(",")
    return f"@{kind}{{{key},\n" + "\n".join(body) + "\n}"


def _bib_escape(value: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
    }
    return "".join(replacements.get(character, character) for character in value)


def _write_docx(markdown: str, path: Path) -> None:
    document = Document()
    document.core_properties.title = "AutoResearch literature report"
    for line in markdown.splitlines():
        if line.startswith("### "):
            document.add_heading(line[4:], level=2)
        elif line.startswith("## "):
            document.add_heading(line[3:], level=1)
        elif line.startswith("# "):
            document.add_heading(line[2:], level=0)
        elif line.startswith("- "):
            document.add_paragraph(_plain_markdown(line[2:]), style="List Bullet")
        elif line.startswith("> "):
            document.add_paragraph(_plain_markdown(line[2:]), style="Quote")
        elif line.strip():
            document.add_paragraph(_plain_markdown(line))
    document.save(str(path))


def _write_pdf(markdown: str, path: Path) -> None:
    font_name, bold_name = _register_font()
    styles = getSampleStyleSheet()
    styles["Normal"].fontName = font_name
    styles["Heading1"].fontName = bold_name
    styles["Heading2"].fontName = bold_name
    story = []
    for line in markdown.splitlines():
        if not line.strip():
            story.append(Spacer(1, 5))
            continue
        if line.startswith("### "):
            story.append(Paragraph(escape(line[4:]), styles["Heading2"]))
        elif line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), styles["Heading1"]))
        elif line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["Title"]))
        else:
            text = _plain_markdown(line.removeprefix("- ").removeprefix("> "))
            story.append(Paragraph(escape(text), styles["Normal"]))
    SimpleDocTemplate(str(path), pagesize=A4).build(story)


def _register_font() -> tuple[str, str]:
    candidates = [
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    bold_candidates = [
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arialbd.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    font = next((path for path in candidates if path.is_file()), None)
    bold_font = next((path for path in bold_candidates if path.is_file()), None)
    if font is None:
        return "Helvetica", "Helvetica-Bold"
    pdfmetrics.registerFont(TTFont("AutoResearchSans", str(font)))
    if bold_font is None:
        bold_name = "AutoResearchSans"
    else:
        pdfmetrics.registerFont(TTFont("AutoResearchSansBold", str(bold_font)))
        bold_name = "AutoResearchSansBold"
    return "AutoResearchSans", bold_name


def _plain_markdown(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = text.replace('\\"', '"')
    return unicodedata.normalize("NFC", text)
