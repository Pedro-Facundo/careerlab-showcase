from careerlab.domain.models import CandidateProfile, Education, Experience
from careerlab.io.serialization import profile_from_dict, to_dict


def test_periodos_parciais_preservam_mes_sem_inventar_dia() -> None:
    profile = CandidateProfile(
        headline="Perfil com datas de precisão parcial",
        experiences=(
            Experience(
                company="Empresa",
                title="Cargo",
                start_period="2023-05",
                end_period="2024-02",
            ),
        ),
        education=(
            Education(
                institution="Instituição",
                course="Curso",
                start_period="2018",
                end_period="2022",
            ),
        ),
    )

    restored = profile_from_dict(to_dict(profile))

    assert restored == profile
    assert restored.experiences[0].start_date is None
    assert restored.experiences[0].start_period == "2023-05"
    assert restored.education[0].start_period == "2018"
    assert restored.education[0].end_period == "2022"
