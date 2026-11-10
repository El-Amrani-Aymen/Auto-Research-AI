"""Shared structural connector contract and search result model."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic import Field

from autoresearch.models import Article, ContractModel


class ConnectorSearchResult(ContractModel):
    query: str = Field(min_length=1)
    count: int = Field(ge=0)
    ids: list[str]
    retstart: int = Field(ge=0)
    retmax: int = Field(ge=0)


class Connector(Protocol):
    def search(
        self, query: str, *, retmax: int = 20, retstart: int = 0
    ) -> ConnectorSearchResult: ...

    def fetch(self, ids: Sequence[str]) -> list[Article]: ...
