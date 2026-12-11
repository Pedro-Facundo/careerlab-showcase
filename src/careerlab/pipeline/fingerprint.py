from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from careerlab.domain.models import JobOpportunity


TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_KEYS = {"gclid", "fbclid", "ref", "referrer", "source"}


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower().strip()
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def canonicalize_url(url: str | None) -> str:
    if not url:
        return ""
    parts = urlsplit(url.strip())
    clean_query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in TRACKING_QUERY_KEYS or lowered.startswith(TRACKING_QUERY_PREFIXES):
            continue
        clean_query.append((key, value))
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(clean_query), ""))


def opportunity_fingerprint(job: JobOpportunity) -> str:
    if job.external_id:
        identity = "external|{}|{}".format(normalize_text(job.source), normalize_text(job.external_id))
    elif job.url:
        identity = "url|{}".format(canonicalize_url(job.url))
    else:
        identity = "content|{}|{}|{}|{}".format(
            normalize_text(job.company),
            normalize_text(job.title),
            normalize_text(job.location),
            normalize_text(job.description),
        )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
