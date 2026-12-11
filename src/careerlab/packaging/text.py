"""Texto simples do pacote, para a linha de comando."""

from __future__ import annotations

from typing import Any

from careerlab.storage.repository import StoredPackage


def package_to_text(record: StoredPackage) -> str:
    p: dict[str, Any] = record.payload
    r = p["resume"]
    k = p["keywords"]
    ats = k["ats"]
    out = [
        f"Pacote v{record.version} [{record.status}] - {p['job']['title']} - {p['job']['company']}",
        f"Vaga: {record.opportunity_fingerprint}",
        f"Campos a preencher: {p['pending_fields']}",
        "",
        "== Currículo ajustado ==",
        r["headline"] or "[preencher]",
    ]
    if r["summary"]:
        out.append(r["summary"])
    out.append("\nExperiência formal:")
    for e in r["experiencia_formal"] or []:
        mark = f"  (casa com: {', '.join(e['highlight'])})" if e["highlight"] else ""
        out.append(f"- {e['title']} - {e['company']} ({e['period']}){mark}  [origem: {e['source']}]")
        if e["summary"]:
            out.append(f"    {e['summary']}")
    if not r["experiencia_formal"]:
        out.append("- (nenhuma registrada)")
    for title, key in (("Projetos aplicados ao trabalho", "projetos_aplicados"),
                       ("Projetos pessoais (não são experiência formal)", "projetos_pessoais")):
        if r[key]:
            out.append(f"\n{title}:")
            for e in r[key]:
                out.append(f"- {e['title']}  [origem: {e['source']}]")
                if e["text"]:
                    out.append(f"    {e['text']}")
    if r["formacao"]:
        out.append("\nFormação:")
        for e in r["formacao"]:
            out.append(f"- {e['course']} - {e['institution']}  [origem: {e['source']}]")
    out.append("\nCompetências (em destaque as que a vaga pede): " + ", ".join(
        f"*{c['name']}*" if c["highlight"] else c["name"] for c in r["competencias"]
    ))
    out += [
        "",
        "== Palavras-chave da vaga ==",
        f"Cobertura: {ats['covered']}/{ats['total']}"
        + (f" ({ats['percent']}%)" if ats["percent"] is not None else "")
        + f"; obrigatórias {ats['required_covered']}/{ats['required_total']}",
        "Cobertas: " + (", ".join(c["keyword"] for c in k["covered"]) or "-"),
        "Faltam: " + (", ".join(m["keyword"] for m in k["missing"]) or "-"),
        "",
        "== Carta de apresentação ==",
        p["cover_letter"]["text"],
        "",
        "== Respostas comuns ==",
    ]
    for a in p["answers"]:
        out.append(f"P: {a['question']}\nR: {a['answer']}")
    if p["warnings"]:
        out += ["", "== Avisos =="] + [f"- {w}" for w in p["warnings"]]
    out += ["", "== Histórico =="] + [
        f"- {e['created_at'][:19]} {e['from_status'] or '-'} -> {e['to_status']}"
        + (f" ({e['note']})" if e["note"] else "")
        for e in record.events
    ]
    return "\n".join(out)
