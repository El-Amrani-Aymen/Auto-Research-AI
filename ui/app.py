"""Streamlit front end for local candidate-thesis research runs."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import cast

import streamlit as st
from pydantic import SecretStr

from autoresearch.models import Gap
from autoresearch.query_agent import QueryPlan, accept_plan
from autoresearch.reporting import (
    evidence_source_label,
    gap_choice_label,
    gap_explanation,
    gap_origin_label,
    gap_status_reason,
    gap_title,
)
from autoresearch.settings import Settings
from autoresearch.theses import infer_candidate_thesis_metadata
from autoresearch.workflow import ResearchRunResult

API_URL = os.environ.get("AUTORESEARCH_API_URL", "http://127.0.0.1:8000").rstrip("/")
_configured_token = Settings().api_token
API_TOKEN = os.environ.get(
    "API_TOKEN",
    _configured_token.get_secret_value() if isinstance(_configured_token, SecretStr) else "",
)
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


def main() -> None:
    st.set_page_config(
        page_title="AutoResearch | Revue de littérature", page_icon="📚", layout="wide"
    )
    _inject_styles()
    _render_header()
    if len(API_TOKEN) < 24:
        st.error("Le service n’est pas configuré. Vérifie le jeton API du serveur.")
        return

    _render_steps()
    st.markdown(
        "<div class='ar-section-label'>ÉTAPE 1 · DOCUMENT CANDIDAT</div>", unsafe_allow_html=True
    )
    with st.container(border=True):
        st.subheader("Importer la thèse candidate")
        st.caption(
            "Dépose un PDF contenant du texte. Le titre et les mots-clés seront "
            "détectés automatiquement."
        )
        pdf = st.file_uploader(
            "Fichier PDF · 50 Mo maximum",
            type=["pdf"],
            help="Le document est utilisé localement par le service pour préparer l’analyse.",
        )
    preview: dict[str, object] | None = None
    file_digest: str | None = None
    title_override = ""
    topic_override = ""
    if pdf is not None:
        pdf_bytes = pdf.getvalue()
        if len(pdf_bytes) > MAX_UPLOAD_BYTES:
            st.error("Le PDF dépasse la limite de 50 Mio.")
        else:
            file_digest = hashlib.sha256(pdf_bytes).hexdigest()
            metadata = infer_candidate_thesis_metadata(
                pdf_bytes, fallback_title=Path(pdf.name).stem
            )
            st.markdown(
                "<div class='ar-section-label'>ÉTAPE 2 · VÉRIFICATION DU SUJET</div>",
                unsafe_allow_html=True,
            )
            with st.container(border=True):
                st.subheader("Informations détectées")
                st.markdown(f"**Titre de la thèse**  \n{metadata.title}")
                st.markdown(f"**Sujet de recherche proposé**  \n{metadata.topic}")
                st.caption(
                    "Ces informations viennent de la première page du PDF. "
                    "Tu peux les corriger si nécessaire."
                )
                with st.expander("Modifier le titre ou le sujet"):
                    title_override = st.text_input(
                        "Titre corrigé",
                        placeholder=metadata.title,
                        key=f"title_override_{file_digest[:12]}",
                    )
                    topic_override = st.text_input(
                        "Sujet corrigé",
                        placeholder=metadata.topic,
                        key=f"topic_override_{file_digest[:12]}",
                    )

            saved_preview = st.session_state.get("autoresearch_query_preview")
            if isinstance(saved_preview, dict) and saved_preview.get("file_digest") == file_digest:
                preview = saved_preview

            if st.button("Préparer la recherche PubMed", type="primary", width="stretch"):
                if not pdf_bytes.startswith(b"%PDF-"):
                    st.error("Le fichier sélectionné ne semble pas être un PDF valide.")
                else:
                    try:
                        with st.spinner("Lecture du PDF et préparation de la recherche PubMed…"):
                            prepared = _submit(
                                pdf.name,
                                title_override.strip() or None,
                                topic_override.strip() or None,
                                pdf_bytes,
                                endpoint="/api/query-plan",
                            )
                        preview = {**prepared, "file_digest": file_digest}
                        st.session_state["autoresearch_query_preview"] = preview
                        st.session_state.pop("autoresearch_query_error", None)
                    except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
                        st.session_state["autoresearch_query_error"] = str(exc)
                        st.session_state.pop("autoresearch_query_preview", None)
                        st.error(f"Impossible de préparer le plan PubMed : {exc}")

            if preview is not None:
                _display_query_preview(preview)
                plan_data = preview.get("query_plan")
                plan = QueryPlan.model_validate(plan_data) if isinstance(plan_data, dict) else None
                resolved_title = str(preview.get("title", metadata.title))
                resolved_topic = str(preview.get("topic", metadata.topic))
                if plan is not None and plan.result_count > 0:
                    st.markdown(
                        "<div class='ar-section-label'>ÉTAPE 3 · ANALYSE</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Valider le plan et lancer l’analyse",
                        type="primary",
                        width="stretch",
                    ):
                        _launch_analysis(
                            pdf.name,
                            resolved_title,
                            resolved_topic,
                            pdf_bytes,
                            accept_plan(plan).model_dump_json(),
                        )
                else:
                    st.warning(
                        "Cette requête ne trouve aucun article PubMed. Tu peux corriger le sujet "
                        "ou lancer l'analyse sans ce plan."
                    )
                    if st.button("Lancer l’analyse sans plan PubMed", width="stretch"):
                        _launch_analysis(pdf.name, resolved_title, resolved_topic, pdf_bytes, None)
            else:
                saved_error = st.session_state.get("autoresearch_query_error")
                if isinstance(saved_error, str):
                    st.warning(
                        "La préparation automatique du plan a échoué. Tu peux quand même lancer "
                        "une recherche générale avec le sujet détecté."
                    )
                    if st.button("Continuer sans plan PubMed", width="stretch"):
                        _launch_analysis(
                            pdf.name,
                            title_override.strip() or metadata.title,
                            topic_override.strip() or metadata.topic,
                            pdf_bytes,
                            None,
                        )

    saved_result = st.session_state.get("autoresearch_result")
    saved_run_id = st.session_state.get("autoresearch_run_id")
    if isinstance(saved_result, dict) and isinstance(saved_run_id, str):
        _display_result(saved_result, saved_run_id)


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container { max-width: 1220px; padding-top: 1.7rem; padding-bottom: 3rem; }
        [data-testid="stAppViewContainer"] { background: #f4f7fb; }
        [data-testid="stHeader"] { background: transparent; }
        h1, h2, h3 { letter-spacing: -0.025em; }
        [data-testid="stMetric"] {
            background: #ffffff; border: 1px solid #dce5ee; border-radius: 12px;
            padding: 14px 16px; box-shadow: 0 2px 8px rgba(21, 44, 66, .035);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: #dce5ee; border-radius: 14px; background: #ffffff;
        }
        div.stButton > button {
            min-height: 2.7rem; border-radius: 9px; font-weight: 600;
            transition: transform .15s ease, box-shadow .15s ease;
        }
        div.stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(12, 93, 128, .16);
        }
        [data-testid="stFileUploader"] section { border-radius: 10px; }
        @keyframes arFadeUp {
            from { opacity: 0; transform: translateY(5px); }
            to { opacity: 1; transform: translateY(0); }
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            animation: arFadeUp .28s ease-out both;
        }
        .ar-hero {
            display: flex; align-items: center; justify-content: space-between; gap: 24px;
            padding: 30px 34px; margin: 0 0 24px; color: #f7fbff;
            background: linear-gradient(122deg, #102b45 0%, #154765 60%, #087c91 100%);
            border: 1px solid rgba(255,255,255,.08); border-radius: 18px;
            box-shadow: 0 12px 28px rgba(16, 43, 69, .14);
        }
        .ar-hero h1 { color: #fff; font-size: clamp(1.7rem, 3vw, 2.35rem); margin: 5px 0 8px; }
        .ar-hero p { color: #d7e6ef; margin: 0; max-width: 700px; line-height: 1.55; }
        .ar-eyebrow { color: #9be2e6; font-size: .72rem; letter-spacing: .14em; font-weight: 700; }
        .ar-hero-badge {
            white-space: nowrap; padding: 12px 16px; border: 1px solid rgba(255,255,255,.22);
            border-radius: 12px; background: rgba(255,255,255,.09); color: #f7fbff;
            font-size: .83rem; font-weight: 600;
        }
        .ar-hero-badge small { display: block; color: #c6d9e4; font-weight: 400; margin-top: 3px; }
        .ar-section-label {
            color: #087c91; font-size: .72rem; font-weight: 750;
            letter-spacing: .12em; margin: 25px 0 8px;
        }
        .ar-steps {
            display: grid; grid-template-columns: repeat(3, 1fr);
            gap: 12px; margin: 10px 0 20px;
        }
        .ar-step {
            display: flex; align-items: center; gap: 12px; padding: 13px 15px;
            border: 1px solid #dce5ee; border-radius: 12px; background: #fff;
        }
        .ar-step-num {
            flex: 0 0 31px; height: 31px; display: grid; place-items: center;
            border-radius: 50%; color: #fff; background: #126c87;
            font-size: .8rem; font-weight: 700;
        }
        .ar-step-title { color: #173247; font-size: .88rem; font-weight: 650; }
        .ar-step-caption { color: #687b8d; font-size: .75rem; margin-top: 2px; }
        @media (max-width: 720px) {
            .ar-hero { align-items: flex-start; flex-direction: column; padding: 24px; }
            .ar-steps { grid-template-columns: 1fr; gap: 8px; }
            .block-container { padding-left: 1rem; padding-right: 1rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_header() -> None:
    st.markdown(
        """
        <div class="ar-hero">
          <div>
            <div class="ar-eyebrow">AUTORESEARCH · ASSISTANT DE REVUE DE LITTÉRATURE</div>
            <h1>Explorer les pistes de recherche</h1>
          <p>À partir d’une thèse candidate, repérer les travaux antérieurs et examiner
             les lacunes documentées.</p>
          </div>
          <div class="ar-hero-badge">Usage académique
            <small>Aucun conseil clinique · validation humaine requise</small>
        </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_steps() -> None:
    st.markdown(
        """
        <div class="ar-steps">
          <div class="ar-step">
            <div class="ar-step-num">1</div><div>
              <div class="ar-step-title">Importer le PDF</div>
              <div class="ar-step-caption">Détection du titre et du sujet</div>
            </div>
          </div>
          <div class="ar-step">
            <div class="ar-step-num">2</div><div>
              <div class="ar-step-title">Vérifier la recherche</div>
              <div class="ar-step-caption">Plan PubMed généré automatiquement</div>
            </div>
          </div>
          <div class="ar-step">
            <div class="ar-step-num">3</div><div>
              <div class="ar-step-title">Analyser les travaux</div>
              <div class="ar-step-caption">Articles, thèses et pistes de recherche</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _submit(
    filename: str,
    title: str | None,
    topic: str | None,
    pdf_bytes: bytes,
    query_plan_json: str | None = None,
    *,
    endpoint: str = "/api/runs",
) -> dict[str, object]:
    boundary = uuid.uuid4().hex
    safe_filename = Path(filename).name.replace('"', "").replace("\r", "").replace("\n", "")
    fields = [("title", title), ("topic", topic)]
    if query_plan_json is not None:
        fields.append(("query_plan_json", query_plan_json))
    body = bytearray()
    for name, value in fields:
        if value is None:
            continue
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        body.extend(value.encode("utf-8") + b"\r\n")
    body.extend(f"--{boundary}\r\n".encode())
    body.extend(
        (
            f'Content-Disposition: form-data; name="thesis_pdf"; filename="{safe_filename}"\r\n'
        ).encode()
    )
    body.extend(b"Content-Type: application/pdf\r\n\r\n")
    body.extend(pdf_bytes + b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode())
    request = urllib.request.Request(
        f"{API_URL}{endpoint}",
        data=bytes(body),
        headers={
            "Authorization": f"Bearer {API_TOKEN}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    return _open_json(request, timeout=240 if endpoint == "/api/query-plan" else 30)


def _display_query_preview(preview: dict[str, object]) -> None:
    raw_plan = preview.get("query_plan")
    if not isinstance(raw_plan, dict):
        st.error("Le serveur n'a pas renvoyé de plan PubMed valide.")
        return
    plan = QueryPlan.model_validate(raw_plan)
    with st.container(border=True):
        st.markdown("### Plan de recherche PubMed")
        st.caption(
            "Généré automatiquement à partir du PDF. Vérifie le sujet et les termes "
            "avant de lancer l’analyse."
        )
        st.markdown(f"**Titre retenu**  \n{preview.get('title', '')}")
        st.markdown(f"**Sujet utilisé**  \n{preview.get('topic', '')}")
        metric_columns = st.columns(3)
        metric_columns[0].metric("Articles trouvés", plan.result_count)
        metric_columns[1].metric("Mots-clés", len(plan.keywords))
        metric_columns[2].metric("Termes MeSH validés", len(plan.mesh_terms))
        st.markdown("**Mots-clés de recherche**")
        st.write(", ".join(plan.keywords) or "Aucun mot-clé proposé")
        st.markdown("**Descripteurs MeSH**")
        st.write(
            ", ".join(term.label for term in plan.mesh_terms) or "Aucun descripteur exact trouvé"
        )
        with st.expander("Consulter la requête et les filtres PubMed"):
            st.code(plan.pubmed_query, language="text")
            pico_columns = st.columns(2)
            pico_columns[0].markdown(f"**Population**  \n{plan.pico.p or 'Non précisée'}")
            pico_columns[1].markdown(
                f"**Intervention / exposition**  \n{plan.pico.i or 'Non précisée'}"
            )
            pico_columns[0].markdown(f"**Comparaison**  \n{plan.pico.c or 'Non précisée'}")
            pico_columns[1].markdown(f"**Résultat étudié**  \n{plan.pico.o or 'Non précisé'}")
            st.caption(
                f"Filtres prévus : depuis {plan.year_from} · Langues : {', '.join(plan.languages)}"
            )


def _launch_analysis(
    filename: str,
    title: str,
    topic: str,
    pdf_bytes: bytes,
    query_plan_json: str | None,
) -> None:
    try:
        submitted = _submit(
            filename, title, topic, pdf_bytes, query_plan_json, endpoint="/api/runs"
        )
        raw_run_id = submitted.get("run_id")
        if not isinstance(raw_run_id, str):
            raise ValueError("L'API n'a pas fourni d'identifiant de recherche.")
        run_id = raw_run_id
        status = _wait_for_run(run_id)
        if status["state"] != "completed":
            st.error(status.get("error") or "L'analyse a échoué.")
            return
        st.session_state["autoresearch_result"] = _get_json(f"/api/runs/{run_id}/result")
        st.session_state["autoresearch_run_id"] = run_id
    except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
        st.error(f"Impossible de terminer l'analyse : {exc}")


def _wait_for_run(run_id: str) -> dict[str, object]:
    progress = st.progress(0, text="En attente du démarrage…")
    state_labels = {
        "queued": "En attente du démarrage…",
        "running": "Analyse des sources en cours…",
        "completed": "Analyse terminée.",
        "failed": "Analyse échouée.",
    }
    # Real thesis runs can take longer than five minutes with a local model.
    for _ in range(1800):
        status = _get_json(f"/api/runs/{run_id}")
        raw_progress = status.get("progress", 0)
        value = raw_progress if isinstance(raw_progress, int) else 0
        state = str(status.get("state", "running"))
        progress.progress(value, text=state_labels.get(state, "Finalisation du rapport…"))
        if status.get("state") in {"completed", "failed"}:
            return status
        time.sleep(1)
    raise TimeoutError(
        "L'analyse dépasse trente minutes ; consulte l'API avec le même identifiant."
    )


def _get_json(path: str) -> dict[str, object]:
    request = urllib.request.Request(
        f"{API_URL}{path}", headers={"Authorization": f"Bearer {API_TOKEN}"}
    )
    return _open_json(request)


def _open_json(request: urllib.request.Request, *, timeout: float = 30) -> dict[str, object]:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"API HTTP {exc.code}: {detail}") from exc
    if not isinstance(payload, dict):
        raise ValueError("L'API a renvoyé une réponse inattendue.")
    return payload


def _display_result(result: dict[str, object], run_id: str) -> None:
    st.markdown(
        "<div class='ar-section-label'>RÉSULTATS DE L’ANALYSE</div>", unsafe_allow_html=True
    )
    st.header("Pistes de recherche proposées")
    typed_result: ResearchRunResult | None = None
    try:
        typed_result = ResearchRunResult.model_validate(result)
    except (TypeError, ValueError):
        pass
    gaps = (
        sorted(
            typed_result.gaps.gaps,
            key=lambda gap: (
                gap.status != "verified",
                not any(
                    evidence.chunk_id.startswith(typed_result.candidate_thesis.thesis_id + ":")
                    for evidence in gap.evidence
                ),
                -len(gap.evidence),
                gap.type,
            ),
        )
        if typed_result is not None
        else []
    )

    if not gaps:
        st.info(
            "Aucune piste exploitable n’a été extraite des documents. "
            "Cela ne permet pas de conclure qu’aucune lacune n’existe."
        )
    else:
        assert typed_result is not None
        for index, gap in enumerate(gaps, start=1):
            _render_gap_card(gap, index, typed_result)
        st.markdown("### Choisir une piste")
        selected_index = st.radio(
            "Sélection",
            options=list(range(len(gaps))),
            format_func=lambda index: gap_choice_label(gaps[index], index + 1),
            index=None,
            label_visibility="collapsed",
            key=f"gap_choice_{run_id}",
        )
        selected_gap = gaps[selected_index] if selected_index is not None else None
        if selected_gap is None:
            st.caption("Sélectionne une piste avant de demander son rapport.")
        if st.button(
            "Générer mon rapport PDF",
            type="primary",
            disabled=selected_gap is None,
            width="stretch",
            key=f"generate_gap_report_{run_id}",
        ):
            assert selected_gap is not None
            try:
                with st.spinner("Préparation du rapport pour la piste choisie…"):
                    report_bytes = _request_gap_report(run_id, selected_gap.id)
                st.session_state[f"gap_report_{run_id}"] = report_bytes
                st.session_state[f"gap_report_id_{run_id}"] = selected_gap.id
                st.success("Le rapport ciblé est prêt.")
            except (OSError, ValueError, urllib.error.URLError) as exc:
                st.error(f"Impossible de générer ce rapport : {exc}")
        saved_pdf = st.session_state.get(f"gap_report_{run_id}")
        saved_gap_id = st.session_state.get(f"gap_report_id_{run_id}")
        if isinstance(saved_pdf, bytes) and saved_gap_id == (
            selected_gap.id if selected_gap is not None else None
        ):
            st.download_button(
                "Télécharger le rapport PDF",
                saved_pdf,
                file_name="rapport-gap-selectionne.pdf",
                mime="application/pdf",
                width="stretch",
                key=f"download_gap_report_{run_id}",
            )

    with st.expander("Détails de l’analyse et exports complets"):
        detail_tabs = st.tabs(["Sources", "Articles", "Thèses", "Rapport complet", "Exports"])
        with detail_tabs[0]:
            coverage = result.get("coverage")
            if isinstance(coverage, dict):
                counts = coverage.get("returned_count", {})
                if isinstance(counts, dict) and counts:
                    columns = st.columns(min(4, len(counts)))
                    for column, (source, count) in zip(columns, counts.items(), strict=False):
                        column.metric(str(source).replace("_", " ").title(), count)
                errors = coverage.get("errors", {})
                if isinstance(errors, dict) and errors:
                    st.warning(
                        "Certaines sources n’ont pas répondu ; "
                        "les résultats peuvent être incomplets."
                    )
                    with st.expander("Détails des sources indisponibles"):
                        st.json(errors)
            query_plan = result.get("query_plan")
            if isinstance(query_plan, dict):
                st.write("Mots-clés :", query_plan.get("keywords", []))
                st.write("Descripteurs MeSH :", query_plan.get("mesh_terms", []))
                with st.expander("Requête PubMed et détails du plan"):
                    st.code(query_plan.get("pubmed_query", ""), language="text")
                    st.json(query_plan)
            with st.expander("Citations exactes des pistes"):
                if typed_result is not None:
                    for index, gap in enumerate(gaps, start=1):
                        st.markdown(f"**Piste {index} — {gap_title(gap)}**")
                        for evidence in gap.evidence:
                            st.caption(evidence_source_label(typed_result, evidence.chunk_id))
                            st.markdown(f"> {evidence.quote}")
        with detail_tabs[1]:
            corpus = result.get("corpus")
            ranked = corpus.get("articles", []) if isinstance(corpus, dict) else []
            rows = []
            if isinstance(ranked, list):
                for item in ranked:
                    if not isinstance(item, dict) or not isinstance(item.get("article"), dict):
                        continue
                    article = item["article"]
                    rows.append(
                        {
                            "Titre": article.get("title", "Sans titre"),
                            "Source": article.get("source", ""),
                            "PMID": article.get("pmid", ""),
                            "DOI": article.get("doi", ""),
                            "Pertinence": item.get("relevance_score", ""),
                        }
                    )
            if rows:
                st.dataframe(rows, width="stretch", hide_index=True)
            else:
                st.info("Aucun article n’est disponible dans ce résultat.")
        with detail_tabs[2]:
            prior_theses = result.get("prior_theses")
            if isinstance(prior_theses, list) and prior_theses:
                for thesis in prior_theses:
                    if isinstance(thesis, dict):
                        title = thesis.get("title", "Thèse sans titre")
                        url = thesis.get("record_url")
                        st.markdown(
                            f"- [{title}]({url})" if isinstance(url, str) and url else f"- {title}"
                        )
            else:
                st.info("Aucune thèse antérieure correspondante n’a été trouvée.")
        with detail_tabs[3]:
            report = result.get("report_markdown", "Aucun rapport disponible.")
            st.markdown(report if isinstance(report, str) else str(report))
        with detail_tabs[4]:
            formats = [
                ("Markdown", "markdown", "text/markdown"),
                (
                    "Word",
                    "word",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
                ("PDF complet", "pdf", "application/pdf"),
                ("BibTeX", "bibtex", "application/x-bibtex"),
                ("JSON", "json", "application/json"),
            ]
            for offset in range(0, len(formats), 3):
                download_columns = st.columns(3)
                for column, (label, extension, mime) in zip(
                    download_columns, formats[offset : offset + 3], strict=False
                ):
                    payload = _download(f"/api/runs/{run_id}/reports/{extension}")
                    column.download_button(
                        label,
                        payload,
                        file_name=f"report.{_suffix(extension)}",
                        mime=mime,
                        width="stretch",
                    )


def _render_gap_card(gap: Gap, index: int, result: ResearchRunResult) -> None:
    with st.container(border=True):
        heading, status_column = st.columns([5, 1])
        heading.markdown(f"### Piste {index} — {gap_title(gap)}")
        if gap.status == "verified":
            status_column.caption("✅ Vérifié")
        else:
            status_column.caption("🟡 À confirmer")
        st.write(gap_explanation(gap))
        st.markdown(f"**Piste extraite :** {_gap_summary(gap.description)}")
        source_labels = list(
            dict.fromkeys(
                evidence_source_label(result, evidence.chunk_id) for evidence in gap.evidence
            )
        )
        if source_labels:
            st.caption("Sources : " + " ; ".join(source_labels))
        else:
            st.caption("Aucune source exploitable n’est reliée à cette piste.")
        st.caption("Origine : " + gap_origin_label(result, gap))
        st.caption(gap_status_reason(gap))
        with st.expander("Détails de cette piste"):
            for evidence in gap.evidence:
                st.markdown(f"**{evidence_source_label(result, evidence.chunk_id)}**")
                st.markdown(f"> {evidence.quote}")
            st.write(_gap_search_summary(gap.negative_search.model_dump(mode="json")))
            if gap.negative_search.lexical_candidates:
                st.markdown("**Correspondances à examiner (non validées manuellement)**")
                for candidate in gap.negative_search.lexical_candidates[:5]:
                    st.markdown(f"- {candidate}")
                remaining = len(gap.negative_search.lexical_candidates) - 5
                if remaining > 0:
                    st.caption(
                        f"{remaining} autre(s) correspondance(s) disponible(s) "
                        "dans le rapport détaillé."
                    )


def _request_gap_report(run_id: str, gap_id: str) -> bytes:
    request = urllib.request.Request(
        f"{API_URL}/api/runs/{run_id}/gap-report",
        data=json.dumps({"gap_id": gap_id}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {API_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return cast(bytes, response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ValueError(f"API HTTP {exc.code}: {detail}") from exc


def _gap_summary(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return "Piste de recherche à examiner."
    summary = value.strip()
    prefixes = (
        "Thesis-stated research gap candidate: ",
        "Repeated or lexically similar explicit limitation/future-work statement: ",
    )
    for prefix in prefixes:
        if summary.startswith(prefix):
            summary = summary.removeprefix(prefix)
            break
    return summary.partition(" (supporting documents:")[0].strip()


def _gap_search_summary(value: object) -> str:
    if not isinstance(value, dict) or value.get("executed") is not True:
        return "La recherche de confirmation n’a pas été lancée."
    sources = value.get("sources")
    source_text = (
        ", ".join(item for item in sources if isinstance(item, str))
        if isinstance(sources, list)
        else ""
    )
    source_text = source_text or "les sources prévues"
    errors = value.get("errors")
    if isinstance(errors, list) and errors:
        return "Recherche incomplète : " + "; ".join(
            item for item in errors if isinstance(item, str)
        )
    if value.get("complete") is True and value.get("hits") == 0:
        return f"Recherche complète dans {source_text} ; aucun résultat lexical apparenté."
    hits = value.get("hits")
    if isinstance(hits, int) and hits > 0:
        return (
            f"{hits} résultat(s) lexicalement apparenté(s) dans la recherche. "
            "Ils doivent être examinés avant de conclure."
        )
    return "La recherche n’est pas complète ; cette piste reste à confirmer."


def _download(path: str) -> bytes:
    request = urllib.request.Request(
        f"{API_URL}{path}", headers={"Authorization": f"Bearer {API_TOKEN}"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return cast(bytes, response.read())


def _suffix(format_name: str) -> str:
    return {"markdown": "md", "word": "docx", "bibtex": "bib"}.get(format_name, format_name)


if __name__ == "__main__":
    main()
