# Mapa do repositório

```text
CareerLab/
├── .github/workflows/       CI
├── data/examples/           fixtures sintéticas versionáveis
├── docs/                    documentação técnica e de produto
│   └── adr/                 decisões arquiteturais
├── schemas/                 contratos JSON de intercâmbio
├── src/careerlab/
│   ├── config.py            configuração por ambiente
│   ├── cli.py               interface operacional local
│   ├── domain/              entidades canônicas
│   ├── io/                  serialização
│   ├── matching/            baseline, v1 e ranking
│   ├── pipeline/            fingerprint e ingestão
│   ├── sources/             contratos e fontes
│   └── storage/             contrato e SQLite
└── tests/                   suíte sem dependência de rede
```

Diretórios operacionais como `data/private/` e `data/runtime/` são criados localmente e não entram no Git.
