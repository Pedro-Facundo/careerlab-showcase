from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import quote

from careerlab.web.data import JobRow, Overview

CSS = """
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1c2330}
main{max-width:1100px;margin:0 auto;padding:16px}
h1{font-size:1.4rem}h2{font-size:1.1rem;margin-top:1.5rem}
a{color:#0b5cad}
.aviso{background:#fff4d6;border:1px solid #e3c25a;padding:8px 12px;border-radius:6px;margin:8px 0}
.erro{background:#fde2e2;border:1px solid #d77;padding:8px 12px;border-radius:6px}
.rev{background:#ffe0b3;border-radius:4px;padding:1px 6px;font-weight:600;white-space:nowrap}
.tag{background:#e6e9ef;border-radius:4px;padding:1px 6px;white-space:nowrap}
table{border-collapse:collapse;width:100%;background:#fff}
th,td{border-bottom:1px solid #e1e4ea;padding:6px 8px;text-align:left;vertical-align:top}
form.f{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
input,select,button{padding:6px;font-size:1rem}
.tbl{overflow-x:auto}
dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 12px}
@media(max-width:600px){dl{grid-template-columns:1fr}}
"""

MATCH_BANDS = ("excellent", "strong", "review", "low", "eliminated")
TRANSITION_BANDS = ("supported", "review", "weak", "unknown")


def e(value: Any) -> str:
    return escape("" if value is None else str(value), quote=True)


def page(title: str, body: str) -> str:
    return (
        "<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<meta name=\"robots\" content=\"noindex,nofollow\">"
        f"<title>{e(title)} - CareerLab</title><style>{CSS}</style></head><body><main>"
        "<h1><a href=\"/\">CareerLab</a> <small>(somente leitura)</small></h1>"
        "<nav><a href=\"/\">Vagas</a> | <a href=\"/revisar\">Para revisar</a> | "
        "<a href=\"/candidaturas\">Candidaturas</a></nav>"
        f"{body}</main></body></html>"
    )


def error_page(message: str) -> str:
    return page("Indisponível", f"<p class=\"erro\">Não foi possível exibir os dados: {e(message)}.</p>")


def not_found_page() -> str:
    return page("Não encontrado", "<p class=\"erro\">Página ou vaga não encontrada.</p><p><a href=\"/\">Voltar</a></p>")


def _options(values, selected: str, label_all: str) -> str:
    opts = [f"<option value=\"\">{e(label_all)}</option>"]
    for v in values:
        sel = " selected" if v == selected else ""
        opts.append(f"<option value=\"{e(v)}\"{sel}>{e(v)}</option>")
    return "".join(opts)


def _review_badge(job: JobRow) -> str:
    if not job.needs_review:
        return ""
    return f"<span class=\"rev\" title=\"{e('; '.join(job.review_reasons))}\">Precisa da sua revisão</span>"


def list_page(overview: Overview, rows: list[JobRow], filters: dict[str, Any]) -> str:
    parts: list[str] = []
    if overview.total == 0:
        parts.append("<p class=\"aviso\">Nenhuma vaga no banco ainda.</p>")
    if overview.stale and overview.newest_seen_at:
        parts.append(
            f"<p class=\"aviso\">Dados possivelmente desatualizados: última vaga vista em {e(overview.newest_seen_at)}.</p>"
        )
    if not overview.has_profile and overview.total:
        parts.append("<p class=\"aviso\">Nenhum perfil armazenado: nota e transição só aparecem se já estiverem registradas.</p>")
    if overview.total > len(overview.jobs):
        parts.append(f"<p class=\"aviso\">Exibindo as {len(overview.jobs)} vagas mais recentes de {overview.total}.</p>")
    sources = sorted({j.source for j in overview.jobs})
    parts.append(
        "<form class=\"f\" method=\"get\" action=\"/\">"
        f"<input name=\"q\" placeholder=\"Cargo ou empresa\" value=\"{e(filters.get('q'))}\">"
        f"<select name=\"source\">{_options(sources, filters.get('source', ''), 'Todas as origens')}</select>"
        f"<select name=\"match_band\">{_options(MATCH_BANDS, filters.get('match_band', ''), 'Toda nota')}</select>"
        f"<select name=\"transition\">{_options(TRANSITION_BANDS, filters.get('transition', ''), 'Toda transição')}</select>"
        f"<label><input type=\"checkbox\" name=\"review\" value=\"1\"{' checked' if filters.get('review') else ''}> "
        "Só o que precisa de revisão</label>"
        "<button type=\"submit\">Filtrar</button></form>"
    )
    parts.append(f"<p>{len(rows)} vaga(s) exibida(s).</p>")
    if overview.total and not rows:
        parts.append("<p class=\"aviso\">Nenhuma vaga corresponde aos filtros.</p>")
    elif rows:
        parts.append(
            "<div class=\"tbl\"><table><thead><tr><th>Vaga</th><th>Origem</th><th>Visto em</th>"
            "<th>Nota</th><th>Transição</th><th>Decisão</th><th>Revisão</th></tr></thead><tbody>"
        )
        for j in rows:
            score = f"{j.score:.1f} ({e(j.match_band)})" if j.score is not None else "-"
            origin = "" if j.match_origin == "registrado" else f" <small>({e(j.match_origin)})</small>"
            trans = e(j.transition_band) if j.transition_band else "-"
            parts.append(
                f"<tr><td><a href=\"/vaga/{quote(j.fingerprint)}\">{e(j.title)}</a><br>{e(j.company)}</td>"
                f"<td>{e(j.source)}</td><td>{e(j.last_seen_at[:10])}</td><td>{score}{origin}</td>"
                f"<td><span class=\"tag\">{trans}</span></td><td>{e(j.decision or 'sem decisão')}</td>"
                f"<td>{_review_badge(j)}</td></tr>"
            )
        parts.append("</tbody></table></div>")
    return page("Vagas", "".join(parts))


def _ul(items) -> str:
    items = list(items or [])
    if not items:
        return "<p>-</p>"
    return "<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>"


def _axis_section(title: str, axis, origin: str, part_header: str, unrecorded: str) -> str:
    out = [f"<h2>{e(title)}</h2>"]
    if not axis.available:
        out.append(f"<p class=\"aviso\">{e(axis.headline)}</p>")
        return "".join(out)
    if origin != "registrado":
        out.append(f"<p class=\"aviso\">{e(unrecorded)}</p>")
    out.append(f"<p>{e(axis.headline)} <span class=\"tag\">{e(axis.band)}</span> <small>({e(axis.algorithm_version)})</small></p>")
    if axis.parts:
        out.append(f"<table><thead><tr><th>{e(part_header)}</th><th>Pontos</th><th>Explicação</th></tr></thead><tbody>")
        for x in axis.parts:
            out.append(f"<tr><td>{e(x.label)}</td><td>{x.points:.1f}</td><td>{e(x.text)}</td></tr>")
        out.append("</tbody></table>")
    for name, items in axis.details:
        out.append(f"<h3>{e(name)}</h3>{_ul(items)}")
    return "".join(out)


def detail_page(d: dict[str, Any]) -> str:
    job = d["job"]
    p: list[str] = ["<p><a href=\"/\">&larr; Voltar à lista</a></p>"]
    p.append(f"<h2>{e(job['title'])} - {e(job['company'])}</h2>")
    if d["review_reasons"]:
        p.append(
            "<p class=\"aviso\"><span class=\"rev\">Precisa da sua revisão</span> "
            + e("; ".join(d["review_reasons"]))
            + ". Esta tela não grava nada: registre a decisão pela linha de comando (careerlab decide).</p>"
        )
    url = job.get("url")
    link = f"<a href=\"{e(url)}\" rel=\"noopener noreferrer\">{e(url)}</a>" if url and str(url).startswith(("http://", "https://")) else e(url or "-")
    p.append(
        "<dl>"
        f"<dt>Origem</dt><dd>{e(job['source'])}</dd>"
        f"<dt>Local</dt><dd>{e(job.get('location') or '-')} ({e(job.get('work_mode'))})</dd>"
        f"<dt>Publicada em</dt><dd>{e(job.get('published_at') or '-')}</dd>"
        f"<dt>Vista pela primeira vez</dt><dd>{e(d['first_seen_at'])}</dd>"
        f"<dt>Vista por último</dt><dd>{e(d['last_seen_at'])}</dd>"
        f"<dt>Link</dt><dd>{link}</dd></dl>"
    )
    ass = d["assessment"]
    if ass.summary:
        p.append(f"<p class=\"aviso\"><strong>Resumo:</strong> {e(ass.summary)}</p>")
    for n in ass.notes:
        p.append(f"<p class=\"aviso\">{e(n)}</p>")
    p.append(_axis_section("Aderência (atende hoje)", ass.adherence, d["match_origin"], "Parte da nota",
        "Calculada agora em memória; sem registro no banco."))
    p.append(_axis_section("Potencial (transição)", ass.potential, d["transition_origin"], "Parte do potencial",
        "Calculado agora em memória; não foi registrado e não vale como revisão do dono."))
    p.append("<h2>Decisões registradas</h2>")
    if d["decisions"]:
        p.append("<ul>" + "".join(
            f"<li>{e(x['decided_at'][:19])} - {e(x['status'])}"
            f"{(' - ' + e(x['reason'])) if x['reason'] else ''}</li>" for x in d["decisions"]
        ) + "</ul>")
    else:
        p.append("<p>Nenhuma decisão humana registrada.</p>")
    p.append(f"<p><a href=\"/pacote/{quote(d['fingerprint'])}\">Pacote de candidatura desta vaga</a></p>")
    p.append(f"<h2>Descrição</h2><pre style=\"white-space:pre-wrap\">{e(job['description'])}</pre>")
    return page(job["title"], "".join(p))


def _num(value) -> str:
    return "-" if value is None else f"{value:.1f}"


def review_page(items) -> str:
    p = [
        "<h2>Para revisar</h2>",
        "<p>Vagas sem nenhuma decisão sua, da maior aderência para a menor. "
        "Aderência e potencial são notas separadas. Esta tela não grava nada: "
        "registre a decisão pela linha de comando (careerlab decide).</p>",
    ]
    if not items:
        p.append("<p class=\"aviso\">Nenhuma vaga aguardando decisão.</p>")
        return page("Para revisar", "".join(p))
    p.append(f"<p>{len(items)} vaga(s).</p>")
    p.append(
        "<div class=\"tbl\"><table><thead><tr><th>Vaga</th><th>Origem</th><th>Aderência</th>"
        "<th>Potencial</th></tr></thead><tbody>"
    )
    for i in items:
        p.append(
            f"<tr><td><a href=\"/vaga/{quote(i.fingerprint)}\">{e(i.title)}</a><br>{e(i.company)}</td>"
            f"<td>{e(i.source)}</td>"
            f"<td>{_num(i.adherence)} <span class=\"tag\">{e(i.adherence_band or '-')}</span></td>"
            f"<td>{_num(i.potential)} <span class=\"tag\">{e(i.potential_band or '-')}</span></td></tr>"
        )
    p.append("</tbody></table></div>")
    return page("Para revisar", "".join(p))


def applications_page(report) -> str:
    p = [
        "<h2>Candidaturas</h2>",
        "<p>Vagas por status (última decisão registrada) e as mais antigas paradas em cada um.</p>",
    ]
    for entry in report:
        p.append(f"<h3>{e(entry.status)}: {entry.count}</h3>")
        if entry.oldest:
            p.append("<ul>" + "".join(
                f"<li>parada há {i.days} dia(s) (desde {e(i.since[:10])}): "
                f"<a href=\"/vaga/{quote(i.fingerprint)}\">{e(i.title)}</a> - {e(i.company)}</li>"
                for i in entry.oldest
            ) + "</ul>")
    return page("Candidaturas", "".join(p))


def package_page(fingerprint: str, record: dict[str, Any] | None) -> str:
    back = f"<p><a href=\"/vaga/{quote(fingerprint)}\">&larr; Voltar à vaga</a></p>"
    if record is None:
        return page(
            "Pacote",
            back + "<p class=\"aviso\">Nenhum pacote para esta vaga. Gere pela linha de comando: "
            "careerlab package build --vaga ID.</p>",
        )
    d = record["payload"]
    r, k = d["resume"], d["keywords"]
    ats = k["ats"]
    p = [back, f"<h2>Pacote de candidatura: {e(d['job']['title'])} - {e(d['job']['company'])}</h2>"]
    p.append(
        f"<p>Versão {e(record['version'])} <span class=\"tag\">{e(record['status'])}</span> "
        f"- {e(d['pending_fields'])} campo(s) <code>[preencher]</code>. "
        "Esta tela só lê: aprovar, descartar e registrar envio são feitos pela linha de comando "
        "(careerlab package approve / discard / sent). Nada é enviado por aqui.</p>"
    )
    p.append("<h3>Palavras-chave da vaga</h3>")
    pct = f" ({e(ats['percent'])}%)" if ats["percent"] is not None else ""
    p.append(
        f"<p>Cobertura: {e(ats['covered'])}/{e(ats['total'])}{pct}; obrigatórias "
        f"{e(ats['required_covered'])}/{e(ats['required_total'])}. <small>{e(ats['note'])}</small></p>"
    )
    p.append("<p><strong>Cobertas:</strong> " + (e(", ".join(c["keyword"] for c in k["covered"])) or "-") + "</p>")
    p.append("<p><strong>Faltam:</strong> " + (e(", ".join(m["keyword"] for m in k["missing"])) or "-") + "</p>")
    p.append("<h3>Currículo ajustado</h3>")
    p.append(f"<p><strong>{e(r['headline'])}</strong></p>")
    if r["summary"]:
        p.append(f"<p>{e(r['summary'])}</p>")
    p.append("<h4>Experiência formal</h4>")
    if r["experiencia_formal"]:
        p.append("<ul>" + "".join(
            f"<li>{e(x['title'])} - {e(x['company'])} ({e(x['period'])})"
            + (f" <span class=\"tag\">casa com: {e(', '.join(x['highlight']))}</span>" if x["highlight"] else "")
            + (f"<br>{e(x['summary'])}" if x["summary"] else "")
            + f" <small>origem: {e(x['source'])}</small></li>"
            for x in r["experiencia_formal"]
        ) + "</ul>")
    else:
        p.append("<p>-</p>")
    for title, key in (("Projetos aplicados ao trabalho", "projetos_aplicados"),
                       ("Projetos pessoais (não são experiência formal)", "projetos_pessoais")):
        if r[key]:
            p.append(f"<h4>{e(title)}</h4><ul>" + "".join(
                f"<li>{e(x['title'])}<br>{e(x['text'])} <small>origem: {e(x['source'])}</small></li>"
                for x in r[key]
            ) + "</ul>")
    if r["formacao"]:
        p.append("<h4>Formação</h4><ul>" + "".join(
            f"<li>{e(x['course'])} - {e(x['institution'])} <small>origem: {e(x['source'])}</small></li>"
            for x in r["formacao"]
        ) + "</ul>")
    p.append("<h4>Competências</h4><p>" + ", ".join(
        f"<strong>{e(c['name'])}</strong>" if c["highlight"] else e(c["name"]) for c in r["competencias"]
    ) + "</p>")
    p.append(f"<h3>Carta de apresentação</h3><pre style=\"white-space:pre-wrap\">{e(d['cover_letter']['text'])}</pre>")
    p.append("<h3>Respostas comuns</h3><dl>" + "".join(
        f"<dt>{e(a['question'])}</dt><dd>{e(a['answer'])}</dd>" for a in d["answers"]
    ) + "</dl>")
    if d["warnings"]:
        p.append("<h3>Avisos</h3>" + _ul(d["warnings"]))
    p.append("<h3>Histórico</h3>" + _ul(
        f"{ev['created_at'][:19]}: {ev['from_status'] or '-'} -> {ev['to_status']}"
        + (f" ({ev['note']})" if ev["note"] else "")
        for ev in record["events"]
    ))
    return page("Pacote de candidatura", "".join(p))
