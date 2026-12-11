from careerlab.domain.models import CandidateProfile, JobOpportunity, Language, WorkMode
from careerlab.matching.v1 import recommendation_band
from careerlab.matching.v1_2 import score_opportunity_v1_2


def _profile() -> CandidateProfile:
    return CandidateProfile(
        headline="Profissional de saúde com experiência técnica",
        skills=(
            "Rotina Laboratorial",
            "Treinamento de Clientes",
            "Troubleshooting",
            "Diagnóstico Laboratorial",
            "IVD",
            "Pós-venda",
        ),
        target_roles=(
            "Application Specialist",
            "Field Application Specialist",
            "Implementation Analyst",
            "Technical Support Specialist",
        ),
        preferred_locations=("Bauru, SP", "Brasil"),
        preferred_work_modes=(WorkMode.ONSITE, WorkMode.HYBRID, WorkMode.REMOTE),
        languages=(
            Language(
                name="Inglês",
                proficiency="Leitura e escrita: intermediário; fala: básico",
            ),
        ),
    )


def test_v1_2_remoto_no_mesmo_pais_pode_ser_match_geografico_completo() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Application Specialist",
        company="Empresa",
        description="Descrição",
        location="Curitiba, PR",
        work_mode=WorkMode.REMOTE,
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert result.algorithm_version == "matching-v1.2"
    assert dict(result.dimension_scores)["location"] == 100.0


def test_v1_2_hibrido_na_mesma_uf_nao_recebe_100_por_brasil() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Application Specialist",
        company="Empresa",
        description="Descrição",
        location="São Paulo, SP",
        work_mode=WorkMode.HYBRID,
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["location"] == 70.0


def test_v1_2_presencial_em_outra_uf_nao_recebe_100_por_brasil() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Application Specialist",
        company="Empresa",
        description="Descrição",
        location="Joaçaba, SC",
        work_mode=WorkMode.ONSITE,
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["location"] == 30.0


def test_v1_2_normaliza_especialista_de_aplicacao() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Especialista de Aplicação",
        company="Empresa",
        description="Descrição",
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["role"] == 100.0


def test_v1_2_normaliza_analista_de_implantacao() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Analista de Implantação - SP",
        company="Empresa",
        description="Descrição",
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["role"] == 100.0


def test_v1_2_nao_transforma_suporte_de_manutencao_em_positivo() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Suporte Técnico Pleno",
        company="Empresa",
        description="Descrição",
        location="São Paulo, SP",
        work_mode=WorkMode.ONSITE,
        required_skills=(
            "Manutenção Preventiva",
            "Manutenção Corretiva",
            "Manutenção Preditiva",
            "Hardware",
            "Eletrônica",
            "Automação Industrial",
            "Automação Hospitalar",
            "Suporte Técnico",
        ),
        preferred_skills=("IVD", "Software"),
        required_languages=("Inglês",),
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["required_skills"] == 0.0
    assert recommendation_band(result) == "low"


def test_v1_2_preserva_negativo_de_dominio_especifico() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Field Application Specialist | NGS",
        company="Empresa",
        description="Descrição",
        location="Cabo de Santo Agostinho, PE",
        required_skills=(
            "NGS",
            "Sequenciamento",
            "Preparação de Bibliotecas",
            "Desenho Experimental",
            "Treinamento de Clientes",
            "Suporte Técnico",
            "Troubleshooting",
        ),
        language_requirements=(
            Language(name="Inglês", proficiency="fluente"),
            Language(name="Espanhol", proficiency="fluente"),
        ),
    )

    result = score_opportunity_v1_2(_profile(), job)

    assert dict(result.dimension_scores)["languages"] == 0.0
    assert recommendation_band(result) == "low"
