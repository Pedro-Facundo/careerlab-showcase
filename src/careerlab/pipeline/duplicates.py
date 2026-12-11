"""Detecção determinística de vagas repetidas entre fontes.

Nada aqui apaga ou funde registros: cada par de vagas ganha, no máximo, um vínculo
com relação, regra e evidência legíveis. Há dois níveis:

- ``DUPLICADA``: evidência forte (mesma URL equivalente ou mesmo conteúdo completo);
- ``POSSIVEL_REPETIDA``: evidência parcial, para revisão humana.

A data de publicação e o ``external_id`` nunca entram nas regras de conteúdo, para que
uma republicação com data nova ou id novo seja reconhecida.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit

from careerlab.domain.models import JobOpportunity
from careerlab.pipeline.fingerprint import normalize_text

DUPLICADA = "duplicada"
POSSIVEL_REPETIDA = "possivel_repetida"

RULE_URL = "url_equivalente"
RULE_CONTEUDO = "mesmo_conteudo"
RULE_TITULO_EMPRESA_LOCAL = "titulo_empresa_local_iguais"

# Parâmetros de rastreio extras, usados só na comparação (não alteram o fingerprint).
_TRACKING_KEYS = {
    "gclid", "fbclid", "msclkid", "ref", "referrer", "source", "src", "trk", "trackingid",
    "refid", "mc_cid", "mc_eid", "igshid", "gh_src", "lipi", "campaign", "origin",
}
_DEFAULT_PORTS = {"http": 80, "https": 443}


@dataclass(frozen=True, slots=True)
class DuplicateEvidence:
    relation: str
    rule: str
    evidence: str


def url_match_key(url: str | None) -> str:
    """Chave de comparação de URL, mais tolerante que ``canonicalize_url``."""
    if not url or not url.strip():
        return ""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if not host:
        return ""
    port = parts.port
    if port and port != _DEFAULT_PORTS.get(parts.scheme.lower()):
        host = f"{host}:{port}"
    path = parts.path.rstrip("/")
    query = sorted(
        (key.lower(), value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in _TRACKING_KEYS and not key.lower().startswith("utm_")
    )
    if not path and not query:
        return ""  # página raiz não identifica uma vaga
    return f"{host}{path.lower()}?{urlencode(query)}" if query else f"{host}{path.lower()}"


def compare_opportunities(a: JobOpportunity, b: JobOpportunity) -> DuplicateEvidence | None:
    """Devolve a melhor evidência de repetição entre duas vagas, ou ``None``."""
    key_a, key_b = url_match_key(a.url), url_match_key(b.url)
    if key_a and key_a == key_b:
        return DuplicateEvidence(DUPLICADA, RULE_URL, f"mesma URL após remover rastreio: {key_a}")

    company, title = normalize_text(a.company), normalize_text(a.title)
    if not company or not title:
        return None
    if company != normalize_text(b.company) or title != normalize_text(b.title):
        return None
    location = normalize_text(a.location)
    if location != normalize_text(b.location):
        return None

    description = normalize_text(a.description)
    where = location or "sem local"
    if description and description == normalize_text(b.description):
        return DuplicateEvidence(
            DUPLICADA,
            RULE_CONTEUDO,
            f"empresa, título, local ({where}) e descrição iguais após normalizar",
        )
    return DuplicateEvidence(
        POSSIVEL_REPETIDA,
        RULE_TITULO_EMPRESA_LOCAL,
        f"empresa, título e local ({where}) iguais, descrição diferente",
    )
