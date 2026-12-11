from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult, OpportunityDecision


@dataclass(frozen=True, slots=True)
class StoredAxisResult:
    id: int
    axis: str
    algorithm_version: str
    profile_hash: str
    opportunity_fingerprint: str
    opportunity_hash: str
    result_hash: str
    payload: dict[str, Any]
    calculated_at: datetime


@dataclass(frozen=True, slots=True)
class OpportunityLink:
    fingerprint: str  # vaga mais nova
    related_fingerprint: str  # vaga de referência (mais antiga)
    relation: str  # "duplicada" ou "possivel_repetida"
    rule: str
    evidence: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class StoredPackage:
    id: int
    opportunity_fingerprint: str
    profile_hash: str
    opportunity_hash: str
    content_hash: str
    version: int
    status: str
    payload: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    events: tuple[dict[str, Any], ...] = ()


class CareerRepository(Protocol):
    def initialize(self) -> None: ...

    def schema_version(self) -> int: ...

    def store_profile(self, profile: CandidateProfile) -> str: ...

    def get_latest_profile(self) -> CandidateProfile | None: ...

    def upsert_opportunity(self, job: JobOpportunity) -> str: ...

    def get_opportunity(self, fingerprint: str) -> JobOpportunity | None: ...

    def get_opportunity_version(
        self, fingerprint: str, opportunity_hash: str
    ) -> JobOpportunity | None: ...

    def list_opportunities(self, limit: int = 100) -> list[tuple[str, JobOpportunity]]: ...

    def list_opportunity_links(
        self, fingerprint: str | None = None, relation: str | None = None
    ) -> list[OpportunityLink]: ...

    def record_decision(self, decision: OpportunityDecision) -> None: ...

    def record_match_result(self, fingerprint: str, result: MatchResult) -> None: ...

    def get_latest_match_result(self, fingerprint: str) -> MatchResult | None: ...

    def record_axis_result(
        self,
        *,
        axis: str,
        algorithm_version: str,
        profile_hash: str,
        opportunity_fingerprint: str,
        opportunity: JobOpportunity,
        payload: dict[str, Any],
    ) -> StoredAxisResult: ...

    def get_latest_axis_result(
        self, opportunity_fingerprint: str, axis: str
    ) -> StoredAxisResult | None: ...

    def list_axis_results(
        self,
        opportunity_fingerprint: str,
        axis: str | None = None,
        limit: int = 100,
    ) -> list[StoredAxisResult]: ...
