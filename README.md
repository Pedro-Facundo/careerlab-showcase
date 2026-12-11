# CareerLab

[![CI](https://github.com/Pedro-Facundo/careerlab-showcase/actions/workflows/ci.yml/badge.svg)](https://github.com/Pedro-Facundo/careerlab-showcase/actions/workflows/ci.yml)

**CareerLab** é um sistema de inteligência de carreira: descobre, normaliza, pontua e acompanha oportunidades profissionais — automatizando o trabalho repetitivo da busca **sem** transformá-la em disparo indiscriminado de currículo.

> *CareerLab is a career-intelligence system: it discovers, normalizes, scores and tracks job opportunities, with an explainable multi-axis matching engine and a human-in-the-loop design. This is a curated public excerpt for evaluation — see "O que não está aqui".*

---

## A ideia

A maioria das ferramentas de busca de emprego otimiza **volume**. O CareerLab otimiza **qualidade e explicabilidade**: cada oportunidade recebe uma nota que pode ser auditada dimensão por dimensão, dados ausentes contam como incerteza (não como compatibilidade), e nenhuma ação externa acontece sem decisão humana.

Além do *match* com a vaga, o sistema modela **potencial de transição** — o quanto uma vaga aproxima a pessoa de uma direção de carreira desejada, não só do que ela já fez.

## Capacidades

- **Domínio canônico** de perfil, vaga, decisão e resultado de matching, com schemas JSON versionados.
- **Perfil profissional versionado por hash**, separando experiência formal, evidências demonstradas, direção desejada e gaps.
- **Ingestão idempotente** com *fingerprint* determinístico e deduplicação entre fontes (sem apagar vagas).
- **Conectores de vagas** plugáveis e isolados (fonte manual JSON + quadros públicos Gupy, Greenhouse e Lever), com `--dry-run`, limite de requisições e intervalo mínimo.
- **Matching explicável e versionado**: `baseline-v0` e `matching-v1`, com score por dimensão (competências obrigatórias/desejáveis, cargo, localização, modalidade, senioridade, idiomas), gaps, justificativas e filtros eliminatórios explícitos. Algoritmos coexistem e mantêm testes de regressão.
- **Elegibilidade multi-eixo** e **potencial de transição** como nota separada da aderência.
- **Pacote de candidatura** (etapa 1, sem envio): gerador determinístico que usa **apenas fatos do perfil**, com máquina de estados de status.
- **Storage SQLite** desacoplado por protocolo, com schema versionado e migrações aditivas; backup e restore consistentes via API nativa de backup do SQLite.
- **Tela web privada** somente leitura (apenas `127.0.0.1`) para revisar vagas, nota e eixo de transição.
- **CLI** completa, incluindo `careerlab smoke` (validação operacional sem rede) e `careerlab health`.

## Princípios de engenharia

1. *Human in the loop* antes de qualquer ação externa.
2. Score sempre explicável.
3. Dado ausente é incerteza, nunca compatibilidade automática.
4. Perfil factual separado de conteúdo gerado.
5. Matching versionado e regressivo.
6. Conectores isolados e substituíveis.
7. Aprendizado por feedback sem apagar o score original.
8. Projeto pessoal não é apresentado como experiência formal de emprego.

## O que não está aqui

Este repositório é um **recorte público para avaliação**. Por privacidade e por ser um sistema em uso, **não** estão incluídos:

- o **perfil profissional real** do autor e qualquer material real de candidatura;
- os **pesos e parâmetros calibrados em vagas reais** (o código de matching/transição está aqui; a calibração fina feita sobre dados reais, não);
- o **deploy de produção** e toda a sua infraestrutura (servidor, backup externo, automações de operação).

O código usa apenas **dados sintéticos** (`data/examples/`, `tests/fixtures/`). Os dados reais vivem fora do Git.

## Quickstart

```bash
python -m venv .venv
. .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

Validação operacional sem rede:

```bash
careerlab smoke --json
```

Banco local, perfil e vaga sintéticos, listar e ranquear:

```bash
careerlab init-db
careerlab health
careerlab import-profile --file data/examples/profile.example.json
careerlab import-job --file data/examples/job.example.json
careerlab list
careerlab rank
```

Tela privada somente leitura:

```bash
careerlab serve-web        # abre em http://127.0.0.1
```

## Documentação

A arquitetura, o modelo de dados, o matching e as decisões de projeto (ADRs) estão em [`docs/`](docs/).

## Licença

Proprietário, **fonte aberta para leitura e avaliação**. Veja [`LICENSE`](LICENSE) e [`CONTRIBUTING.md`](CONTRIBUTING.md). Feedback é muito bem-vindo nas *Issues* e *Discussions*.
