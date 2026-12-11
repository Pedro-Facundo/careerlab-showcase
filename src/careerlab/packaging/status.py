from __future__ import annotations

RASCUNHO = "rascunho"
AGUARDANDO = "aguardando_aprovacao"
APROVADO = "aprovado"
ENVIADO_MANUAL = "enviado_manual"
DESCARTADO = "descartado"

STATUSES = (RASCUNHO, AGUARDANDO, APROVADO, ENVIADO_MANUAL, DESCARTADO)

ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    RASCUNHO: (AGUARDANDO, DESCARTADO),
    AGUARDANDO: (APROVADO, DESCARTADO),
    APROVADO: (ENVIADO_MANUAL, DESCARTADO),
    ENVIADO_MANUAL: (),
    DESCARTADO: (),
}


class InvalidTransition(ValueError):
    """Mudança de status fora do fluxo permitido."""


def check_transition(current: str, new: str) -> None:
    if current not in ALLOWED_TRANSITIONS:
        raise InvalidTransition(f"status desconhecido: {current}")
    if new not in ALLOWED_TRANSITIONS[current]:
        permitted = ", ".join(ALLOWED_TRANSITIONS[current]) or "nenhum (status final)"
        raise InvalidTransition(
            f"não é possível ir de '{current}' para '{new}'; permitido: {permitted}"
        )
