from careerlab.domain.models import JobOpportunity
from careerlab.pipeline.fingerprint import canonicalize_url, opportunity_fingerprint


def test_tracking_na_url_nao_altera_identidade() -> None:
    clean = canonicalize_url("https://example.com/jobs/123?utm_source=a&foo=bar")
    other = canonicalize_url("https://example.com/jobs/123?utm_source=b&foo=bar")
    assert clean == other == "https://example.com/jobs/123?foo=bar"


def test_external_id_e_fonte_formam_identidade_estavel() -> None:
    first = JobOpportunity(
        source="portal",
        external_id="ABC-123",
        title="Cargo antigo",
        company="Empresa",
        description="Descrição antiga",
    )
    updated = JobOpportunity(
        source="portal",
        external_id="ABC-123",
        title="Cargo atualizado",
        company="Empresa",
        description="Descrição atualizada",
    )
    assert opportunity_fingerprint(first) == opportunity_fingerprint(updated)


def test_vagas_sem_id_diferentes_nao_colidem() -> None:
    first = JobOpportunity(
        source="manual",
        title="Key Account Manager",
        company="Empresa A",
        description="Descrição",
    )
    second = JobOpportunity(
        source="manual",
        title="Key Account Manager",
        company="Empresa B",
        description="Descrição",
    )
    assert opportunity_fingerprint(first) != opportunity_fingerprint(second)
