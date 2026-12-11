from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from careerlab.domain.models import CandidateProfile, JobOpportunity, MatchResult
from careerlab.matching.v1 import recommendation_band
from careerlab.matching.v1_2 import score_opportunity_v1_2


@dataclass(frozen=True, slots=True)
class RankedOpportunity:
    fingerprint: str
    job: JobOpportunity
    match: MatchResult
    band: str


def rank_opportunities(
    profile: CandidateProfile,
    opportunities: Iterable[tuple[str, JobOpportunity]],
) -> list[RankedOpportunity]:
    ranked = [
        RankedOpportunity(
            fingerprint=fingerprint,
            job=job,
            match=(result := score_opportunity_v1_2(profile, job)),
            band=recommendation_band(result),
        )
        for fingerprint, job in opportunities
    ]
    ranked.sort(key=lambda item: (item.match.eliminated, -item.match.total_score, item.job.company, item.job.title))
    return ranked
