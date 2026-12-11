from careerlab.domain.models import CandidateProfile, JobOpportunity, Language, WorkMode
from careerlab.matching.v1 import recommendation_band
from careerlab.matching.v1_1 import score_opportunity_v1_1


def _profile() -> CandidateProfile:
    return CandidateProfile(
        headline="Profissional de saúde com experiência técnica",
        skills=(
            "Rotina Laboratorial",
            "Treinamento de Clientes",
            "Troubleshooting",
            "Diagnóstico Laboratorial",
            "IVD",
        ),
        target_roles=(
            "Application Specialist",
            "Field Application Specialist",
            "Healthcare Implementation Consultant",
            "Technical Support Specialist",
        ),
        preferred_locations=("Brasil",),
        preferred_work_modes=(WorkMode.ONSITE, WorkMode.HYBRID, WorkMode.REMOTE),
        languages=(
            Language(
                name="Inglês",
                proficiency="Leitura e escrita: intermediário; fala: básico",
            ),
        ),
    )


def test_v1_1_normaliza_nivel_do_cargo_e_localizacao_brasil() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Application Specialist I",
        company="Empresa",
        description="Descrição",
        location="Paraná, Brasil",
        work_mode=WorkMode.REMOTE,
        required_skills=(
            "Experiência Laboratorial",
            "Instalação de Equipamentos",
            "Validação de Equipamentos",
            "Treinamento de Clientes",
            "Suporte Técnico",
            "Suporte Científico",
            "Troubleshooting",
        ),
        preferred_skills=("Diagnóstico Laboratorial", "Otimização de Processos"),
        required_languages=("Inglês",),
    )

    result = score_opportunity_v1_1(_profile(), job)

    dimensions = dict(result.dimension_scores)
    assert result.algorithm_version == "matching-v1.1"
    assert dimensions["role"] == 100.0
    assert dimensions["location"] == 100.0
    assert dimensions["required_skills"] == 42.86
    assert recommendation_band(result) == "strong"


def test_v1_1_normaliza_plural_de_applications() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Field Applications Specialist",
        company="Empresa",
        description="Descrição",
        location="Sorocaba, SP",
    )

    result = score_opportunity_v1_1(_profile(), job)

    dimensions = dict(result.dimension_scores)
    assert dimensions["role"] == 100.0
    assert dimensions["location"] == 100.0


def test_v1_1_alias_laboratorial_e_conservador() -> None:
    profile = _profile()

    alias_job = JobOpportunity(
        source="fixture",
        title="Application Specialist",
        company="Empresa",
        description="Descrição",
        required_skills=("Experiência Laboratorial",),
    )
    broad_job = JobOpportunity(
        source="fixture",
        title="Application Specialist",
        company="Empresa",
        description="Descrição",
        required_skills=("Banco de Sangue",),
    )

    alias_result = score_opportunity_v1_1(profile, alias_job)
    broad_result = score_opportunity_v1_1(profile, broad_job)

    assert dict(alias_result.dimension_scores)["required_skills"] == 100.0
    assert dict(broad_result.dimension_scores)["required_skills"] == 0.0


def test_v1_1_nao_premia_idioma_acima_do_nivel_demonstrado() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Technical Application Specialist (TAS) Brasil",
        company="Empresa",
        description="Descrição",
        location="São Paulo, SP",
        required_skills=(
            "Banco de Sangue",
            "Hemocentro",
            "Hemoterapia",
            "Imuno-hematologia",
            "NAT",
            "Treinamento de Clientes",
            "Validação",
            "Demonstração de Produtos",
            "Suporte Técnico",
        ),
        preferred_skills=("Diagnóstico Laboratorial",),
        language_requirements=(Language(name="Inglês", proficiency="avançado"),),
    )

    result = score_opportunity_v1_1(_profile(), job)

    dimensions = dict(result.dimension_scores)
    assert dimensions["languages"] == 0.0
    assert recommendation_band(result) == "low"


def test_v1_1_mantem_suporte_de_manutencao_como_negativo() -> None:
    job = JobOpportunity(
        source="fixture",
        title="Suporte Técnico Pleno",
        company="Empresa",
        description="Descrição",
        location="São Paulo, SP",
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

    result = score_opportunity_v1_1(_profile(), job)

    assert dict(result.dimension_scores)["required_skills"] == 0.0
    assert recommendation_band(result) == "low"
