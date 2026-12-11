"""Gerador determinístico do pacote de candidatura (sem LLM, sem rede).

Regras:
- só entram fatos do perfil: experiências e formação registradas, idiomas e
  evidências com verificação diferente de `unverified`;
- nada é inventado: ano, resultado, cargo ou habilidade que não esteja no
  perfil não aparece; campo sem fato vira `[preencher]`;
- projeto pessoal nunca vira experiência formal: fica em seção própria;
- cada afirmação carrega a origem (`source`) no perfil.
"""

from __future__ import annotations

from typing import Any

from careerlab.domain.models import (
    CandidateProfile,
    Education,
    EvidenceType,
    EvidenceVerification,
    Experience,
    JobOpportunity,
    ProfessionalEvidence,
)
from careerlab.pipeline.fingerprint import normalize_text

ALGORITHM_VERSION = "package-v0.1"
PLACEHOLDER = "[preencher]"

KIND_FORMAL = "experiência formal"
KIND_WORK_PROJECT = "projeto aplicado ao trabalho"
KIND_PERSONAL = "projeto pessoal (não é experiência formal)"
KIND_DECLARED = "competência declarada no perfil"
KIND_OTHER = "formação ou outra evidência"

_EVIDENCE_KIND = {
    EvidenceType.WORK_EXPERIENCE: KIND_FORMAL,
    EvidenceType.WORK_PROJECT: KIND_WORK_PROJECT,
    EvidenceType.PERSONAL_PROJECT: KIND_PERSONAL,
}


def count_placeholders(payload: Any) -> int:
    """Conta ocorrências de `[preencher]` em todo o conteúdo do pacote."""
    if isinstance(payload, str):
        return payload.count(PLACEHOLDER)
    if isinstance(payload, dict):
        return sum(count_placeholders(v) for v in payload.values())
    if isinstance(payload, (list, tuple)):
        return sum(count_placeholders(v) for v in payload)
    return 0


def _contains(text: str, keyword: str) -> bool:
    norm_text, norm_kw = normalize_text(text), normalize_text(keyword)
    return bool(norm_kw) and f" {norm_kw} " in f" {norm_text} "


def _found(keywords: list[str], *texts: str) -> list[str]:
    return [kw for kw in keywords if any(_contains(t, kw) for t in texts if t)]


def _verified(item: ProfessionalEvidence) -> bool:
    return item.verification != EvidenceVerification.UNVERIFIED


def _period(exp: Experience) -> str:
    start = exp.start_period or (exp.start_date.isoformat() if exp.start_date else None)
    end = exp.end_period or (exp.end_date.isoformat() if exp.end_date else None)
    if start and end:
        return f"{start} a {end}"
    if start:
        return f"desde {start} (término não informado)"
    return PLACEHOLDER


def _job_keywords(job: JobOpportunity) -> list[tuple[str, str]]:
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for kind, values in (("obrigatória", job.required_skills), ("desejável", job.preferred_skills)):
        for value in values:
            key = normalize_text(value)
            if key and key not in seen:
                seen.add(key)
                out.append((value, kind))
    return out


def _coverage(
    profile: CandidateProfile, keywords: list[tuple[str, str]]
) -> dict[str, list[dict[str, str]]]:
    """Para cada palavra-chave, as origens no perfil que a sustentam."""
    names = [k for k, _ in keywords]
    result: dict[str, list[dict[str, str]]] = {k: [] for k in names}

    def add(texts: tuple[str, ...], source: str, kind: str) -> None:
        for kw in _found(names, *texts):
            result[kw].append({"source": source, "kind": kind})

    for i, exp in enumerate(profile.experiences):
        add((*exp.skills, exp.summary, exp.title), f"experiences[{i}]", KIND_FORMAL)
    for j, ev in enumerate(profile.evidence):
        if not _verified(ev):
            continue
        kind = _EVIDENCE_KIND.get(ev.evidence_type, KIND_OTHER)
        add((*ev.competencies, ev.title), f"evidence[{j}] ({ev.verification.value})", kind)
    add(tuple(profile.skills), "skills", KIND_DECLARED)
    return result


def _experience_section(profile: CandidateProfile, names: list[str]) -> list[dict[str, Any]]:
    entries = []
    for i, exp in enumerate(profile.experiences):
        hits = _found(names, *exp.skills, exp.summary, exp.title)
        entries.append((i, exp, hits))
    # Mais palavras-chave da vaga primeiro; depois mais recente; depois ordem original.
    entries.sort(key=lambda t: (-len(t[2]), _recency_desc(t[1]), t[0]))
    section = []
    for i, exp, hits in entries:
        section.append(
            {
                "title": exp.title,
                "company": exp.company,
                "period": _period(exp),
                "summary": exp.summary,
                "skills": list(exp.skills),
                "highlight": hits,
                "source": f"experiences[{i}]",
            }
        )
    return section


def _recency_desc(exp: Experience) -> str:
    raw = exp.start_period or (exp.start_date.isoformat() if exp.start_date else "")
    # Inverte caracteres numéricos para ordenar do mais recente ao mais antigo.
    return "".join(chr(ord("9") - int(c) + ord("0")) if c.isdigit() else c for c in raw[:7])


def _evidence_section(
    profile: CandidateProfile, names: list[str], wanted: EvidenceType
) -> list[dict[str, Any]]:
    section = []
    for j, ev in enumerate(profile.evidence):
        if ev.evidence_type != wanted or not _verified(ev):
            continue
        text = " ".join(p for p in (ev.context, ev.action, ev.outcome) if p)
        section.append(
            {
                "title": ev.title,
                "text": text,
                "competencies": list(ev.competencies),
                "highlight": _found(names, *ev.competencies, ev.title),
                "source": f"evidence[{j}] ({ev.verification.value})",
            }
        )
    section.sort(key=lambda s: (-len(s["highlight"]), s["source"]))
    return section


def _education_section(profile: CandidateProfile) -> list[dict[str, Any]]:
    out = []
    for i, edu in enumerate(profile.education):
        out.append(
            {
                "course": edu.course,
                "institution": edu.institution,
                "level": edu.level,
                "period": _education_period(edu),
                "source": f"education[{i}]",
            }
        )
    return out


def _education_period(edu: Education) -> str:
    end = edu.end_period or (edu.completed_at.isoformat() if edu.completed_at else None)
    return f"concluído em {end}" if end else ""


def _skills_ordered(profile: CandidateProfile, names: list[str]) -> list[dict[str, Any]]:
    covered = [s for s in profile.skills if _found(names, s)]
    rest = [s for s in profile.skills if s not in covered]
    return [
        {"name": s, "highlight": s in covered, "source": "skills"} for s in (*covered, *rest)
    ]


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " e " + items[-1]


def _cover_letter(
    profile: CandidateProfile,
    job: JobOpportunity,
    resume: dict[str, Any],
    covered: list[str],
) -> dict[str, Any]:
    sources: list[str] = []
    paragraphs = [f"Prezados(as) da {job.company},"]
    paragraphs.append(
        f"Tenho interesse na vaga de {job.title}. "
        + (f"Meu perfil: {profile.headline}." if profile.headline else f"Meu perfil: {PLACEHOLDER}.")
    )
    sources.append("headline")

    formal = resume["experiencia_formal"]
    if formal:
        top = formal[0]
        paragraphs.append(
            f"Em experiência formal, atuei como {top['title']} na {top['company']} "
            f"({top['period']})."
            + (f" {top['summary']}" if top["summary"] else "")
        )
        sources.append(top["source"])
    else:
        paragraphs.append(f"Minha experiência formal mais relevante: {PLACEHOLDER}.")

    if covered:
        paragraphs.append(
            f"Das competências pedidas pela vaga, tenho respaldo no meu perfil para: {_join(covered)}."
        )
        sources.append("palavras-chave cobertas (ver currículo)")
    else:
        paragraphs.append(
            f"Das competências pedidas pela vaga, as que posso afirmar com respaldo: {PLACEHOLDER}."
        )

    applied = resume["projetos_aplicados"]
    if applied:
        paragraphs.append(f"No trabalho, também apliquei: {applied[0]['title']}.")
        sources.append(applied[0]["source"])
    personal = resume["projetos_pessoais"]
    if personal:
        paragraphs.append(
            f"Como projeto pessoal (fora de experiência formal), desenvolvi: {personal[0]['title']}."
        )
        sources.append(personal[0]["source"])

    paragraphs.append("Fico à disposição para conversar.")
    paragraphs.append(f"Atenciosamente,\n{PLACEHOLDER}")
    return {"text": "\n\n".join(paragraphs), "sources": sources}


def _answers(
    profile: CandidateProfile,
    job: JobOpportunity,
    covered_required: list[str],
) -> list[dict[str, Any]]:
    answers: list[dict[str, Any]] = []

    def add(question: str, answer: str, sources: list[str]) -> None:
        answers.append({"question": question, "answer": answer, "sources": sources})

    add(
        f"Por que você quer a vaga de {job.title} na {job.company}?",
        f"Tenho interesse na vaga de {job.title} na {job.company}. "
        + (
            f"Meu perfil tem respaldo em: {_join(covered_required)}. "
            if covered_required
            else ""
        )
        + f"Motivação pessoal: {PLACEHOLDER}.",
        ["palavras-chave cobertas"],
    )
    add(
        "Qual a sua pretensão salarial?",
        PLACEHOLDER,
        [],
    )
    add("Quando você pode começar?", PLACEHOLDER, [])
    if profile.willing_to_travel is None:
        add("Tem disponibilidade para viagens?", PLACEHOLDER, [])
    else:
        add(
            "Tem disponibilidade para viagens?",
            "Sim." if profile.willing_to_travel else "Não.",
            ["willing_to_travel"],
        )
    if profile.preferred_work_modes:
        add(
            "Qual modelo de trabalho você prefere?",
            _join([m.value for m in profile.preferred_work_modes]) + " (preferência declarada).",
            ["preferred_work_modes"],
        )
    else:
        add("Qual modelo de trabalho você prefere?", PLACEHOLDER, [])
    if profile.preferred_locations:
        add(
            "Onde você mora ou prefere trabalhar?",
            _join(list(profile.preferred_locations)) + " (preferência declarada).",
            ["preferred_locations"],
        )
    else:
        add("Onde você mora ou prefere trabalhar?", PLACEHOLDER, [])
    if profile.languages:
        add(
            "Quais idiomas você fala?",
            _join([f"{l.name} ({l.proficiency})" for l in profile.languages]) + ".",
            [f"languages[{i}]" for i in range(len(profile.languages))],
        )
    else:
        add("Quais idiomas você fala?", PLACEHOLDER, [])
    if profile.education:
        edu = profile.education[0]
        add(
            "Qual a sua formação?",
            f"{edu.course}, {edu.institution}" + (f" ({edu.level})" if edu.level else "") + ".",
            ["education[0]"],
        )
    else:
        add("Qual a sua formação?", PLACEHOLDER, [])
    return answers


def build_package_payload(
    profile: CandidateProfile,
    job: JobOpportunity,
    *,
    fingerprint: str,
    profile_hash: str,
    opportunity_hash: str,
) -> dict[str, Any]:
    """Monta o conteúdo do pacote. Mesmas entradas, mesma saída (determinístico)."""
    keywords = _job_keywords(job)
    names = [k for k, _ in keywords]
    coverage = _coverage(profile, keywords)

    covered = [
        {"keyword": k, "kind": kind, "supported_by": coverage[k]}
        for k, kind in keywords
        if coverage[k]
    ]
    missing = [{"keyword": k, "kind": kind} for k, kind in keywords if not coverage[k]]
    required_total = sum(1 for _, kind in keywords if kind == "obrigatória")
    required_covered = sum(1 for c in covered if c["kind"] == "obrigatória")
    ats = {
        "covered": len(covered),
        "total": len(keywords),
        "percent": round(100 * len(covered) / len(keywords), 1) if keywords else None,
        "required_covered": required_covered,
        "required_total": required_total,
        "note": "Cobertura simples de palavras-chave da vaga; não é a nota de nenhum sistema real.",
    }

    resume = {
        "headline": profile.headline,
        "summary": profile.summary,
        "experiencia_formal": _experience_section(profile, names),
        "projetos_aplicados": _evidence_section(profile, names, EvidenceType.WORK_PROJECT),
        "projetos_pessoais": _evidence_section(profile, names, EvidenceType.PERSONAL_PROJECT),
        "formacao": _education_section(profile),
        "competencias": _skills_ordered(profile, names),
        "idiomas": [
            {"name": l.name, "proficiency": l.proficiency, "source": f"languages[{i}]"}
            for i, l in enumerate(profile.languages)
        ],
    }

    covered_names = [c["keyword"] for c in covered]
    covered_required = [c["keyword"] for c in covered if c["kind"] == "obrigatória"]

    warnings: list[str] = []
    ignored = sum(1 for ev in profile.evidence if not _verified(ev))
    if ignored:
        warnings.append(f"{ignored} evidência(s) não verificada(s) ignorada(s): não contam como fato.")
    has_formal_work = any(
        ev.evidence_type == EvidenceType.WORK_EXPERIENCE and _verified(ev) for ev in profile.evidence
    ) or bool(profile.experiences)
    if job.min_years_experience and not has_formal_work:
        warnings.append(
            f"A vaga pede {job.min_years_experience:g} ano(s) de experiência e o perfil não tem "
            "experiência formal registrada; projeto pessoal não supre esse requisito."
        )
    if missing:
        warnings.append(
            "Palavras-chave sem respaldo no perfil: "
            + ", ".join(m["keyword"] for m in missing)
            + ". Não foram adicionadas ao currículo."
        )

    payload = {
        "algorithm_version": ALGORITHM_VERSION,
        "fingerprint": fingerprint,
        "profile_hash": profile_hash,
        "opportunity_hash": opportunity_hash,
        "job": {
            "title": job.title,
            "company": job.company,
            "url": job.url,
            "location": job.location,
        },
        "resume": resume,
        "keywords": {"covered": covered, "missing": missing, "ats": ats},
        "cover_letter": _cover_letter(profile, job, resume, covered_names),
        "answers": _answers(profile, job, covered_required),
        "warnings": warnings,
    }
    payload["pending_fields"] = count_placeholders(payload)
    return payload
