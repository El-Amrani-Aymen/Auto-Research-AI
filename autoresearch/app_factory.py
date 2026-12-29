"""Build the configured research workflow shared by CLI and HTTP applications."""

from pathlib import Path

from autoresearch.cache.disk import DiskCache
from autoresearch.connectors.base import Connector
from autoresearch.connectors.europepmc import EuropePMCConnector
from autoresearch.connectors.openalex import OpenAlexConnector
from autoresearch.connectors.pubmed import PubMedConnector
from autoresearch.extraction import ExtractionAgent
from autoresearch.http.factory import create_http_client
from autoresearch.identifiers import CrossrefLookup, PubMedLookup
from autoresearch.llm.factory import create_llm_client
from autoresearch.proposals import ThesisQuestionAgent
from autoresearch.query_agent import MeshResolver, QueryPlanner
from autoresearch.rag import ChromaChunkIndex, HashingEmbedder
from autoresearch.settings import Settings
from autoresearch.synthesis import SynthesisAgent
from autoresearch.theses import HalThesisConnector
from autoresearch.workflow import CandidateThesisWorkflow


def create_candidate_workflow(settings: Settings) -> CandidateThesisWorkflow:
    ncbi_email = settings.ncbi_email or settings.contact_email
    if not ncbi_email:
        raise ValueError("set NCBI_EMAIL or CONTACT_EMAIL for PubMed queries")
    http = create_http_client(settings)
    pubmed = PubMedConnector(
        http,
        email=ncbi_email,
        tool=settings.ncbi_tool,
        api_key=settings.ncbi_api_key,
    )
    connectors: dict[str, Connector] = {
        "PubMed": pubmed,
        "Europe PMC": EuropePMCConnector(http),
        "OpenAlex": OpenAlexConnector(http, email=settings.openalex_email),
    }
    llm = create_llm_client(settings)
    query_planner = QueryPlanner(llm, MeshResolver(http), pubmed)

    def create_run_rag_index(run_id: str) -> ChromaChunkIndex:
        safe_run_id = run_id.replace("-", "")
        if not safe_run_id.isalnum():
            raise ValueError("run id contains characters that cannot be used in the RAG path")
        return ChromaChunkIndex(
            settings.cache_dir / "rag" / safe_run_id,
            HashingEmbedder(),
            DiskCache(settings.cache_dir, "rag-embeddings"),
        )

    return CandidateThesisWorkflow(
        thesis_connector=HalThesisConnector(http),
        article_connectors=connectors,
        extraction_agent=ExtractionAgent(
            llm, Path("prompts/extraction/v1.md").read_text(encoding="utf-8")
        ),
        synthesis_agent=SynthesisAgent(
            llm, Path("prompts/synthesis/v1.md").read_text(encoding="utf-8")
        ),
        proposal_agent=ThesisQuestionAgent(
            llm, Path("prompts/proposals/v1.md").read_text(encoding="utf-8")
        ),
        query_planner=query_planner,
        doi_lookup=CrossrefLookup(http),
        pmid_lookup=PubMedLookup(pubmed),
        rag_index_factory=create_run_rag_index,
    )
