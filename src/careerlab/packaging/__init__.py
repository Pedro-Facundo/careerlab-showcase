"""Pacote de candidatura: currículo ajustado, carta e respostas, sem LLM e sem envio."""

from careerlab.packaging.builder import (
    ALGORITHM_VERSION,
    PLACEHOLDER,
    build_package_payload,
    count_placeholders,
)
from careerlab.packaging.status import (
    ALLOWED_TRANSITIONS,
    STATUSES,
    InvalidTransition,
    check_transition,
)

__all__ = [
    "ALGORITHM_VERSION",
    "ALLOWED_TRANSITIONS",
    "PLACEHOLDER",
    "STATUSES",
    "InvalidTransition",
    "build_package_payload",
    "check_transition",
    "count_placeholders",
]
