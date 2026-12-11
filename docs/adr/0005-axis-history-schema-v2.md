# ADR 0005: histórico multi-eixo referencia perfil e versão imutável da oportunidade

## Status

Aceita para implementação no schema v2.

## Contexto

O CareerLab já possui dois tipos de identidade com comportamentos diferentes:

- `profile_versions` é imutável e identificado por `profile_hash`;
- `opportunities` representa o estado mais recente da vaga e atualiza `payload_json` por `fingerprint`.

Esse segundo comportamento é adequado para ingestão e deduplicação, mas não é suficiente para auditoria histórica de elegibilidade ou de futuros eixos. Um resultado pode ter sido calculado contra uma versão enriquecida ou corrigida da vaga e, depois, o mesmo `fingerprint` passar a apontar para outro payload.

O histórico atual de `match_results` também não registra explicitamente o `profile_hash` usado em cada cálculo. Os resultados existentes são legítimos e não devem receber backfill por inferência.

A `eligibility-v0.2` tornou necessário resolver essa identidade antes de persistir o eixo.

## Decisão

O schema SQLite passa de `1` para `2` e adiciona duas tabelas.

### `opportunity_versions`

Snapshot imutável de cada conteúdo de oportunidade efetivamente conhecido pelo storage.

Campos:

```text
opportunity_fingerprint
opportunity_hash
payload_json
created_at
```

A chave primária é composta por `opportunity_fingerprint + opportunity_hash`.

`opportunity_hash` é SHA-256 do JSON canônico do `JobOpportunity`, com chaves ordenadas e separadores estáveis.

`opportunities` continua existindo e continua representando a versão mais recente. Cada `upsert_opportunity` também registra, de forma idempotente, o snapshot correspondente em `opportunity_versions`.

Na migração `1 -> 2`, somente o payload atual de cada oportunidade existente é materializado como snapshot inicial. Isso não tenta reconstruir versões históricas anteriores.

### `axis_results`

Histórico genérico para novos eixos, começando por `eligibility` e preparado para `transition_potential`.

Campos:

```text
id
axis
algorithm_version
profile_hash
opportunity_fingerprint
opportunity_hash
result_hash
payload_json
calculated_at
```

Cada resultado referencia:

- um `profile_hash` já existente em `profile_versions`;
- um snapshot imutável de oportunidade em `opportunity_versions`;
- a versão explícita do algoritmo;
- o payload completo do resultado.

### Idempotência

`result_hash` é SHA-256 da identidade canônica composta por:

```text
axis
algorithm_version
profile_hash
opportunity_fingerprint
opportunity_hash
payload
```

Uma repetição exata da mesma avaliação retorna o registro já existente em vez de criar ruído histórico.

Uma mudança de perfil, versão da oportunidade, algoritmo ou resultado cria um novo registro append-only.

`calculated_at` não participa de `result_hash`.

### Leitura

O repositório expõe:

- gravação idempotente de resultado de eixo;
- último resultado por oportunidade e eixo;
- histórico por oportunidade, opcionalmente filtrado por eixo;
- recuperação do payload exato da oportunidade por `fingerprint + opportunity_hash`.

## Migração

A migração é executada por `SQLiteOpportunityRepository.initialize()`.

Para banco com `PRAGMA user_version = 1`:

1. criar as novas tabelas e índices com `IF NOT EXISTS`;
2. materializar um snapshot canônico do payload atual de cada linha de `opportunities`;
3. elevar `PRAGMA user_version` para `2`;
4. preservar integralmente `profile_versions`, `opportunities`, `opportunity_decisions` e `match_results`.

Nenhum `match_result` histórico recebe `profile_hash` ou `opportunity_hash` por inferência.

Rollback de dados continua sendo realizado por backup/restore, separado do rollback de código.

## Consequências

### Positivas

- elegibilidade passa a poder ser auditada sem depender do estado atual da vaga;
- perfil usado no cálculo fica explicitamente identificado;
- futuras alterações da oportunidade não invalidam o histórico;
- o mesmo contrato pode receber `transition_potential` sem nova tabela por eixo;
- retries exatos são idempotentes;
- resultados materialmente diferentes continuam preservados.

### Custos

- cada mudança relevante de payload da vaga cria um snapshot adicional;
- o health passa a esperar e contar duas tabelas novas;
- schema v2 exige migração controlada em produção antes de qualquer persistência real de elegibilidade.

## Limites

Esta decisão não:

- altera `matching-v1.2`;
- altera `eligibility-v0.1` ou `eligibility-v0.2`;
- migra os 48 `match_results` históricos para `axis_results`;
- tenta descobrir qual perfil foi usado em resultados antigos;
- define ainda a persistência da saída composta dos três eixos;
- define `transition_potential`.

## Critério de validação operacional

Antes de gravar elegibilidade real em produção:

1. backup consistente do schema 1;
2. implantação versionada do código com schema 2;
3. migração para `user_version=2`;
4. confirmação de `profile_versions=2`, `opportunities=16`, `match_results=48`;
5. confirmação de `opportunity_versions=16` após o backfill inicial;
6. `axis_results=0` imediatamente após a migração;
7. `quick_check=ok` e health verde;
8. somente depois persistir um primeiro resultado controlado de elegibilidade e validar leitura/idempotência;
9. backup após a validação.
