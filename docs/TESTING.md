# Estratégia de testes

## Objetivo

O CareerLab precisa ser confiável antes de ganhar automação externa. O núcleo continua testável sem rede, credenciais ou serviços de terceiros.

## Camadas

### Unidade

Cobrem funções determinísticas:

- normalização;
- canonicalização de URL;
- fingerprint;
- serialização;
- dimensões do matching;
- faixas de recomendação;
- ranking.

### Persistência

Usam SQLite temporário criado pelo `tmp_path` do pytest:

- upsert idempotente;
- recuperação de oportunidade;
- versionamento de perfil;
- persistência de MatchResult;
- integridade de decisão;
- versão de schema;
- `PRAGMA quick_check`;
- backup consistente;
- restauração com safety backup;
- proteção contra sidecars WAL/SHM antigos durante restore.

### Smoke end to end de teste

`tests/test_fixture_pipeline.py` percorre o fluxo principal com fixtures sintéticas:

```text
perfil -> vaga -> storage -> matching -> persistência -> decisão
```

### Smoke operacional

`careerlab smoke` é independente do pytest e pode ser executado no host. Ele cria um banco temporário, testa idempotência, matching, persistência, decisão e health e depois descarta tudo.

Nenhuma rede é usada e o banco operacional não é modificado.

### CI

O CI compila `src`, executa `careerlab --help`, `careerlab smoke --json` e `pytest -q` nas versões 3.11, 3.12 e 3.13 do Python.

## Regras para novos conectores

Um conector externo deve ter duas camadas de teste:

1. parser/normalizador usando fixture local sem rede;
2. smoke opcional de integração, isolado da suíte principal e sem credenciais gravadas no repositório.

Falha ou indisponibilidade de integração externa não pode tornar impossível testar o núcleo.

## Regressão de matching

Quando começarmos a calibrar com vagas reais, será criado um conjunto anonimizado de casos de referência com expectativa de faixa e justificativas relevantes.

A atualização de pesos ou algoritmo deverá comparar a versão nova contra esse conjunto antes de substituir a versão ativa.
