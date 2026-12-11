from careerlab.domain.models import CandidateProfile
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def test_perfil_identico_nao_cria_nova_versao_logica(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    profile = CandidateProfile(
        headline="Gerente de Contas",
        skills=("vendas B2B",),
    )

    first_hash = repository.store_profile(profile)
    second_hash = repository.store_profile(profile)

    assert first_hash == second_hash
    assert repository.get_latest_profile() == profile


def test_perfil_modificado_vira_nova_versao(tmp_path) -> None:
    repository = SQLiteOpportunityRepository(tmp_path / "careerlab.db")
    repository.initialize()
    first = CandidateProfile(headline="Gerente de Contas")
    second = CandidateProfile(headline="Key Account Manager")

    first_hash = repository.store_profile(first)
    second_hash = repository.store_profile(second)

    assert first_hash != second_hash
    assert repository.get_latest_profile() == second
