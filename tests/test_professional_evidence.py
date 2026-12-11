from careerlab.domain.models import (
    CandidateProfile,
    EvidenceType,
    EvidenceVerification,
    ProfessionalEvidence,
)
from careerlab.io.serialization import profile_from_dict, to_dict


def test_professional_evidence_round_trip_preserva_contexto_e_transferibilidade() -> None:
    evidence = ProfessionalEvidence(
        title="Implantação de integração técnica",
        evidence_type=EvidenceType.PERSONAL_PROJECT,
        competencies=("integração de sistemas", "troubleshooting", "automação"),
        context="Necessidade de conectar serviços independentes em um fluxo confiável.",
        action="Estruturou integração, tratamento de falhas e validação operacional.",
        outcome="Fluxo funcional com health e recuperação conhecidos.",
        transferable_to=("implementation", "application support", "technical operations"),
        verification=EvidenceVerification.USER_CONFIRMED,
        source_refs=("private:project-notes",),
    )
    profile = CandidateProfile(
        headline="Profissional em transição para funções técnicas",
        skills=("automação", "integração de sistemas"),
        evidence=(evidence,),
    )

    restored = profile_from_dict(to_dict(profile))

    assert restored == profile
    assert restored.evidence[0].competencies == (
        "integração de sistemas",
        "troubleshooting",
        "automação",
    )
    assert restored.evidence[0].verification is EvidenceVerification.USER_CONFIRMED


def test_profile_antigo_sem_evidence_continua_compativel() -> None:
    restored = profile_from_dict(
        {
            "headline": "Perfil legado",
            "skills": ["comunicação"],
        }
    )

    assert restored.evidence == ()
