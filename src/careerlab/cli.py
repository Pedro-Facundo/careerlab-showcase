from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from careerlab.config import Settings
from careerlab.domain.models import OpportunityDecision, OpportunityStatus
from careerlab.io.serialization import job_from_dict, profile_from_dict, to_dict
from careerlab.matching.baseline import score_opportunity
from careerlab.matching.ranking import rank_opportunities
from careerlab.matching.v1 import recommendation_band, score_opportunity_v1
from careerlab.matching.v1_1 import score_opportunity_v1_1
from careerlab.matching.v1_2 import score_opportunity_v1_2
from careerlab.operations import (
    backup_database,
    database_health,
    package_version,
    restore_database,
    run_smoke,
)
from careerlab.storage.sqlite import SQLiteOpportunityRepository


def _read_json(path: str | Path) -> dict:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _repo(path: str) -> SQLiteOpportunityRepository:
    repository = SQLiteOpportunityRepository(path)
    repository.initialize()
    return repository


def _latest_profile(repository: SQLiteOpportunityRepository):
    profile = repository.get_latest_profile()
    if profile is None:
        raise SystemExit("Nenhum perfil armazenado. Use import-profile primeiro.")
    return profile


def _print_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def cmd_init(args: argparse.Namespace) -> int:
    _repo(args.db)
    print(f"Banco inicializado: {args.db}")
    return 0


def cmd_import_profile(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    profile = profile_from_dict(_read_json(args.file))
    profile_hash = repository.store_profile(profile)
    print(profile_hash)
    return 0


def cmd_show_profile(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    _print_json(to_dict(_latest_profile(repository)))
    return 0


def cmd_import_job(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    job = job_from_dict(_read_json(args.file))
    fingerprint = repository.upsert_opportunity(job)
    print(fingerprint)
    return 0


def _run_board_source(args: argparse.Namespace, nome: str) -> int:
    from careerlab.pipeline.ingestion import ingest_opportunities

    if nome == "greenhouse":
        from careerlab.sources.greenhouse import GreenhouseError as erro
        from careerlab.sources.greenhouse import GreenhouseSource as fonte
    else:
        from careerlab.sources.lever import LeverError as erro
        from careerlab.sources.lever import LeverSource as fonte

    source = fonte(
        company=args.empresa,
        term=args.termo,
        remote=args.remoto,
        limit=args.limite,
        max_requests=args.max_requisicoes,
        min_interval=args.intervalo,
    )
    try:
        jobs = list(source.collect())
    except erro as exc:
        raise SystemExit(f"Erro na fonte {nome}: {exc}") from exc
    if args.dry_run:
        _print_json(
            {
                "dry_run": True,
                "requisicoes": source.requests_made,
                "vagas": [
                    {
                        "external_id": job.external_id,
                        "title": job.title,
                        "company": job.company,
                        "location": job.location,
                        "work_mode": job.work_mode.value,
                        "url": job.url,
                    }
                    for job in jobs
                ],
            }
        )
        return 0
    report = ingest_opportunities(_repo(args.db), jobs)
    _print_json(
        {
            "dry_run": False,
            "requisicoes": source.requests_made,
            "recebidas": report.received,
            "unicas": report.unique,
            "duplicadas": report.duplicates,
            "possiveis_repetidas": report.possible_duplicates,
        }
    )
    return 0


def cmd_source_greenhouse(args: argparse.Namespace) -> int:
    return _run_board_source(args, "greenhouse")


def cmd_source_lever(args: argparse.Namespace) -> int:
    return _run_board_source(args, "lever")


def cmd_source_gupy(args: argparse.Namespace) -> int:
    from careerlab.pipeline.ingestion import ingest_opportunities
    from careerlab.sources.gupy import GupyError, GupySource

    source = GupySource(
        term=args.termo,
        city=args.cidade,
        state=args.estado,
        remote=args.remoto,
        limit=args.limite,
        max_requests=args.max_requisicoes,
        min_interval=args.intervalo,
    )
    try:
        jobs = list(source.collect())
    except GupyError as exc:
        raise SystemExit(f"Erro na fonte Gupy: {exc}") from exc
    if args.dry_run:
        _print_json(
            {
                "dry_run": True,
                "requisicoes": source.requests_made,
                "vagas": [
                    {
                        "external_id": job.external_id,
                        "title": job.title,
                        "company": job.company,
                        "location": job.location,
                        "work_mode": job.work_mode.value,
                        "url": job.url,
                    }
                    for job in jobs
                ],
            }
        )
        return 0
    report = ingest_opportunities(_repo(args.db), jobs)
    _print_json(
        {
            "dry_run": False,
            "requisicoes": source.requests_made,
            "recebidas": report.received,
            "unicas": report.unique,
            "duplicadas": report.duplicates,
            "possiveis_repetidas": report.possible_duplicates,
        }
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    rows = repository.list_opportunities(limit=args.limit)
    output = [
        {
            "fingerprint": fingerprint,
            "title": job.title,
            "company": job.company,
            "source": job.source,
            "location": job.location,
        }
        for fingerprint, job in rows
    ]
    _print_json(output)
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    if args.profile:
        profile = profile_from_dict(_read_json(args.profile))
    else:
        profile = _latest_profile(repository)

    if args.job:
        job = job_from_dict(_read_json(args.job))
    else:
        job = repository.get_opportunity(args.fingerprint)
        if job is None:
            raise SystemExit(f"Vaga não encontrada: {args.fingerprint}")

    if args.engine == "baseline":
        result = score_opportunity(profile, job)
    elif args.engine == "v1.2":
        result = score_opportunity_v1_2(profile, job)
    elif args.engine == "v1.1":
        result = score_opportunity_v1_1(profile, job)
    else:
        result = score_opportunity_v1(profile, job)

    if args.fingerprint:
        repository.record_match_result(args.fingerprint, result)

    output = to_dict(result)
    output["recommendation_band"] = recommendation_band(result)
    _print_json(output)
    return 0


def cmd_rank(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    profile = _latest_profile(repository)
    ranked = rank_opportunities(profile, repository.list_opportunities(limit=args.limit))
    output = []
    for item in ranked:
        repository.record_match_result(item.fingerprint, item.match)
        output.append(
            {
                "fingerprint": item.fingerprint,
                "title": item.job.title,
                "company": item.job.company,
                "score": item.match.total_score,
                "band": item.band,
                "missing_skills": list(item.match.missing_skills),
                "eliminated": item.match.eliminated,
            }
        )
    _print_json(output)
    return 0


def cmd_decide(args: argparse.Namespace) -> int:
    repository = _repo(args.db)
    if repository.get_opportunity(args.fingerprint) is None:
        raise SystemExit(f"Vaga não encontrada: {args.fingerprint}")
    decision = OpportunityDecision(
        opportunity_fingerprint=args.fingerprint,
        status=OpportunityStatus(args.status),
        reason=args.reason or "",
    )
    repository.record_decision(decision)
    print(f"Decisão registrada: {decision.status.value}")
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    payload = database_health(args.db)
    if args.json:
        _print_json(payload)
    else:
        status = "healthy" if payload["healthy"] else "unhealthy"
        print(f"CareerLab: {status}")
        print(f"Banco: {payload['database_path']}")
        print(f"Schema: {payload['schema_version']}/{payload['expected_schema_version']}")
        print(f"SQLite quick_check: {payload['quick_check']}")
        if payload["errors"]:
            print("Erros: " + ", ".join(payload["errors"]))
    return 0 if payload["healthy"] else 1


def cmd_smoke(args: argparse.Namespace) -> int:
    payload = run_smoke()
    if args.json:
        _print_json(payload)
    else:
        print("CareerLab smoke: OK")
        print(f"Matching: {payload['algorithm_version']}")
        print(f"Schema: {payload['schema_version']}")
        print(f"Score sintético: {payload['score']} ({payload['band']})")
        print("Rede utilizada: não")
    return 0


def cmd_backup_db(args: argparse.Namespace) -> int:
    output = Path(args.output) if args.output else Path(args.db).with_name(
        "careerlab-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".sqlite"
    )
    backup_database(args.db, output)
    print(str(output))
    return 0


def cmd_restore_db(args: argparse.Namespace) -> int:
    if not args.yes:
        raise SystemExit("Restauração altera o banco atual. Repita com --yes após confirmar o backup.")
    restored, safety = restore_database(args.input, args.db, args.safety_backup_dir)
    payload = {
        "restored": str(restored),
        "safety_backup": str(safety) if safety else None,
        "health": database_health(restored),
    }
    _print_json(payload)
    return 0 if payload["health"]["healthy"] else 1


def cmd_serve_web(args: argparse.Namespace) -> int:
    from careerlab.web.server import serve

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        serve(Path(args.db), args.host, args.port)
    except ValueError as exc:
        raise SystemExit(str(exc))
    return 0


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def cmd_review_queue(args: argparse.Namespace) -> int:
    from careerlab.reports import load_review_queue
    from careerlab.web.data import DataUnavailable

    try:
        items = load_review_queue(Path(args.db), args.limit)
    except DataUnavailable as exc:
        raise SystemExit(f"Não foi possível ler o banco: {exc}")
    if not items:
        print("Nenhuma vaga aguardando decisão.")
        return 0
    print(f"Para revisar: {len(items)} vaga(s) sem decisão (maior aderência primeiro)")
    for item in items:
        print(
            f"- aderência {_fmt(item.adherence)} ({item.adherence_band or '-'}) | "
            f"potencial {_fmt(item.potential)} ({item.potential_band or '-'}) | "
            f"{item.title} - {item.company} [{item.fingerprint}]"
        )
    return 0


def cmd_applications_report(args: argparse.Namespace) -> int:
    from careerlab.reports import load_application_report
    from careerlab.web.data import DataUnavailable

    try:
        report = load_application_report(Path(args.db))
    except DataUnavailable as exc:
        raise SystemExit(f"Não foi possível ler o banco: {exc}")
    print("Candidaturas por status")
    for entry in report:
        print(f"{entry.status}: {entry.count}")
        for item in entry.oldest:
            print(f"    parada há {item.days} dia(s) (desde {item.since[:10]}): {item.title} - {item.company} [{item.fingerprint}]")
    return 0


def _package_fingerprint(repository: SQLiteOpportunityRepository, value: str) -> str:
    if repository.get_opportunity(value) is not None:
        return value
    matches = [fp for fp, _ in repository.list_opportunities(limit=100000) if fp.startswith(value)]
    if len(matches) == 1 and len(value) >= 8:
        return matches[0]
    raise SystemExit(f"Vaga não encontrada (ou prefixo ambíguo): {value}")


def _latest_package(repository: SQLiteOpportunityRepository, fingerprint: str):
    record = repository.get_latest_package(fingerprint)
    if record is None:
        raise SystemExit("Nenhum pacote para esta vaga. Use: careerlab package build --vaga ID")
    return record


def cmd_package_build(args: argparse.Namespace) -> int:
    from careerlab.packaging import build_package_payload
    from careerlab.storage.sqlite import opportunity_payload_hash

    repository = _repo(args.db)
    fingerprint = _package_fingerprint(repository, args.vaga)
    stored = repository.get_latest_profile_with_hash()
    if stored is None:
        raise SystemExit("Nenhum perfil armazenado. Use import-profile primeiro.")
    profile_hash, profile = stored
    job = repository.get_opportunity(fingerprint)
    payload = build_package_payload(
        profile,
        job,
        fingerprint=fingerprint,
        profile_hash=profile_hash,
        opportunity_hash=opportunity_payload_hash(job)[0],
    )
    record, created = repository.record_package(fingerprint, payload)
    print(
        ("Pacote criado" if created else "Pacote já existia (mesmas entradas)")
        + f": versão {record.version}, status {record.status}, "
        f"{record.payload['pending_fields']} campo(s) a preencher"
    )
    return 0


def cmd_package_show(args: argparse.Namespace) -> int:
    from careerlab.packaging.text import package_to_text

    repository = _repo(args.db)
    record = _latest_package(repository, _package_fingerprint(repository, args.vaga))
    if args.json:
        _print_json(
            {"id": record.id, "version": record.version, "status": record.status,
             "events": list(record.events), "payload": record.payload}
        )
    else:
        print(package_to_text(record))
    return 0


def _package_move(args: argparse.Namespace, new_status: str, label: str) -> int:
    from careerlab.packaging import InvalidTransition

    repository = _repo(args.db)
    record = _latest_package(repository, _package_fingerprint(repository, args.vaga))
    try:
        updated = repository.transition_package(record.id, new_status, getattr(args, "motivo", None) or "")
    except InvalidTransition as exc:
        raise SystemExit(str(exc))
    print(f"Pacote v{updated.version}: {label} (status {updated.status}). Nada foi enviado.")
    return 0


def cmd_package_submit(args: argparse.Namespace) -> int:
    return _package_move(args, "aguardando_aprovacao", "marcado para aprovação")


def cmd_package_approve(args: argparse.Namespace) -> int:
    return _package_move(args, "aprovado", "aprovado")


def cmd_package_discard(args: argparse.Namespace) -> int:
    return _package_move(args, "descartado", "descartado")


def cmd_package_sent(args: argparse.Namespace) -> int:
    return _package_move(args, "enviado_manual", "registrado como enviado manualmente")


def cmd_version(args: argparse.Namespace) -> int:
    print(package_version())
    return 0


def build_parser() -> argparse.ArgumentParser:
    settings = Settings.from_env()
    default_db = str(settings.database_path)

    parser = argparse.ArgumentParser(prog="careerlab", description="CareerLab CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-db", help="Inicializa o banco local")
    init_parser.add_argument("--db", default=default_db)
    init_parser.set_defaults(func=cmd_init)

    profile_parser = subparsers.add_parser("import-profile", help="Versiona um perfil JSON")
    profile_parser.add_argument("--file", required=True)
    profile_parser.add_argument("--db", default=default_db)
    profile_parser.set_defaults(func=cmd_import_profile)

    show_profile_parser = subparsers.add_parser("show-profile", help="Exibe o perfil mais recente")
    show_profile_parser.add_argument("--db", default=default_db)
    show_profile_parser.set_defaults(func=cmd_show_profile)

    import_parser = subparsers.add_parser("import-job", help="Importa uma vaga JSON")
    import_parser.add_argument("--file", required=True)
    import_parser.add_argument("--db", default=default_db)
    import_parser.set_defaults(func=cmd_import_job)

    source_parser = subparsers.add_parser("source", help="Busca vagas em fontes externas")
    source_sub = source_parser.add_subparsers(dest="source_name", required=True)
    gupy_parser = source_sub.add_parser("gupy", help="Busca vagas no portal público da Gupy")
    gupy_parser.add_argument("--termo")
    gupy_parser.add_argument("--cidade")
    gupy_parser.add_argument("--estado")
    gupy_parser.add_argument("--remoto", action="store_true")
    gupy_parser.add_argument("--limite", type=int, default=50)
    gupy_parser.add_argument("--max-requisicoes", type=int, default=10)
    gupy_parser.add_argument("--intervalo", type=float, default=1.0, help="segundos entre requisições")
    gupy_parser.add_argument("--dry-run", action="store_true", help="só mostra o que entraria")
    gupy_parser.add_argument("--db", default=default_db)
    gupy_parser.set_defaults(func=cmd_source_gupy)

    for board, ajuda, handler in (
        ("greenhouse", "Busca vagas no quadro público de uma empresa no Greenhouse", cmd_source_greenhouse),
        ("lever", "Busca vagas no quadro público de uma empresa no Lever", cmd_source_lever),
    ):
        board_parser = source_sub.add_parser(board, help=ajuda)
        board_parser.add_argument("--empresa", required=True, help="identificador da empresa no quadro")
        board_parser.add_argument("--termo")
        board_parser.add_argument("--remoto", action="store_true")
        board_parser.add_argument("--limite", type=int, default=50)
        board_parser.add_argument("--max-requisicoes", type=int, default=10)
        board_parser.add_argument("--intervalo", type=float, default=1.0, help="segundos entre requisições")
        board_parser.add_argument("--dry-run", action="store_true", help="só mostra o que entraria")
        board_parser.add_argument("--db", default=default_db)
        board_parser.set_defaults(func=handler)

    list_parser = subparsers.add_parser("list", help="Lista vagas armazenadas")
    list_parser.add_argument("--db", default=default_db)
    list_parser.add_argument("--limit", type=int, default=20)
    list_parser.set_defaults(func=cmd_list)

    score_parser = subparsers.add_parser("score", help="Calcula o score de uma vaga")
    score_parser.add_argument("--profile", help="Perfil JSON. Se omitido, usa o perfil versionado mais recente.")
    source_group = score_parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--job", help="Arquivo JSON da vaga")
    source_group.add_argument("--fingerprint", help="Fingerprint de uma vaga armazenada")
    score_parser.add_argument("--engine", choices=("v1.2", "v1.1", "v1", "baseline"), default="v1.2")
    score_parser.add_argument("--db", default=default_db)
    score_parser.set_defaults(func=cmd_score)

    rank_parser = subparsers.add_parser("rank", help="Ordena vagas armazenadas pelo matching padrão v1.2")
    rank_parser.add_argument("--db", default=default_db)
    rank_parser.add_argument("--limit", type=int, default=50)
    rank_parser.set_defaults(func=cmd_rank)

    decide_parser = subparsers.add_parser("decide", help="Registra decisão humana")
    decide_parser.add_argument("--fingerprint", required=True)
    decide_parser.add_argument("--status", required=True, choices=[item.value for item in OpportunityStatus])
    decide_parser.add_argument("--reason")
    decide_parser.add_argument("--db", default=default_db)
    decide_parser.set_defaults(func=cmd_decide)

    health_parser = subparsers.add_parser("health", help="Valida banco, schema e integridade SQLite")
    health_parser.add_argument("--db", default=default_db)
    health_parser.add_argument("--json", action="store_true")
    health_parser.set_defaults(func=cmd_health)

    smoke_parser = subparsers.add_parser("smoke", help="Executa smoke end to end sintético sem rede")
    smoke_parser.add_argument("--json", action="store_true")
    smoke_parser.set_defaults(func=cmd_smoke)

    backup_parser = subparsers.add_parser("backup-db", help="Cria backup consistente do SQLite")
    backup_parser.add_argument("--db", default=default_db)
    backup_parser.add_argument("--output")
    backup_parser.set_defaults(func=cmd_backup_db)

    restore_parser = subparsers.add_parser("restore-db", help="Restaura backup SQLite validado")
    restore_parser.add_argument("--db", default=default_db)
    restore_parser.add_argument("--input", required=True)
    restore_parser.add_argument("--safety-backup-dir")
    restore_parser.add_argument("--yes", action="store_true")
    restore_parser.set_defaults(func=cmd_restore_db)

    web_parser = subparsers.add_parser(
        "serve-web", help="Tela privada somente leitura (escuta apenas em 127.0.0.1)"
    )
    web_parser.add_argument("--db", default=default_db)
    web_parser.add_argument("--host", default="127.0.0.1")
    web_parser.add_argument("--port", type=int, default=18770)
    web_parser.set_defaults(func=cmd_serve_web)

    queue_parser = subparsers.add_parser(
        "review-queue", help="Vagas sem decisão, por aderência, com o potencial ao lado (somente leitura)"
    )
    queue_parser.add_argument("--db", default=default_db)
    queue_parser.add_argument("--limit", type=int, default=0, help="0 = todas")
    queue_parser.set_defaults(func=cmd_review_queue)

    report_parser = subparsers.add_parser(
        "applications-report", help="Candidaturas por status e as mais antigas paradas (somente leitura)"
    )
    report_parser.add_argument("--db", default=default_db)
    report_parser.set_defaults(func=cmd_applications_report)

    package_parser = subparsers.add_parser(
        "package", help="Pacote de candidatura (currículo, carta, respostas); nunca envia nada"
    )
    package_sub = package_parser.add_subparsers(dest="package_command", required=True)
    for name, func, help_text in (
        ("build", cmd_package_build, "Gera (ou reaproveita) o pacote da vaga, como rascunho"),
        ("show", cmd_package_show, "Mostra o pacote mais recente da vaga"),
        ("submit", cmd_package_submit, "Rascunho -> aguardando aprovação"),
        ("approve", cmd_package_approve, "Aguardando aprovação -> aprovado (decisão do dono)"),
        ("discard", cmd_package_discard, "Descarta o pacote"),
        ("sent", cmd_package_sent, "Aprovado -> enviado manualmente (registro; o envio é seu)"),
    ):
        sub = package_sub.add_parser(name, help=help_text)
        sub.add_argument("--vaga", required=True, help="fingerprint (ou prefixo único, 8+ caracteres)")
        sub.add_argument("--db", default=default_db)
        if name == "show":
            sub.add_argument("--json", action="store_true")
        if name in ("discard", "approve", "sent"):
            sub.add_argument("--motivo")
        sub.set_defaults(func=func)

    version_parser = subparsers.add_parser("version", help="Exibe a versão do pacote")
    version_parser.set_defaults(func=cmd_version)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
