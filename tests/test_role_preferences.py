from careerlab.domain.models import (
    CandidateProfile,
    RolePreference,
    RolePreferenceTier,
)
from careerlab.io.serialization import profile_from_dict, to_dict


def test_role_preferences_preservam_prioridade_e_racional() -> None:
    profile = CandidateProfile(
        headline="Perfil em transição",
        target_roles=("Implementation Specialist",),
        role_preferences=(
            RolePreference(
                role="Implementation Specialist",
                tier=RolePreferenceTier.PRIMARY,
                rationale="Usa integração, implantação e troubleshooting.",
            ),
            RolePreference(
                role="Account Executive",
                tier=RolePreferenceTier.FALLBACK,
                rationale="Experiência transferível, mas não é a direção principal.",
            ),
        ),
    )

    restored = profile_from_dict(to_dict(profile))

    assert restored == profile
    assert restored.role_preferences[0].tier is RolePreferenceTier.PRIMARY
    assert restored.role_preferences[1].tier is RolePreferenceTier.FALLBACK


def test_profile_antigo_sem_role_preferences_continua_compativel() -> None:
    restored = profile_from_dict(
        {
            "headline": "Perfil legado",
            "target_roles": ["Analista"],
        }
    )

    assert restored.role_preferences == ()
