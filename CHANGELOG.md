# Changelog

## Não lançado (aderência e potencial)

- Tela privada mostra aderência e potencial como duas notas separadas, cada uma com explicação textual das partes (issue #15). Cálculo na leitura, sem migração.

## Unreleased

### Added

- pacote de candidatura (etapa 1, sem envio): `careerlab package build|show|submit|approve|discard|sent`, gerador determinístico só com fatos do perfil, nota de palavras-chave, tabelas `application_packages*` (schema 4, migração aditiva) e página `/pacote/<vaga>` somente leitura;
- deduplicação entre fontes: tabela `opportunity_links` (schema 3, migração aditiva) com vínculos `duplicada` (URL equivalente ou mesmo conteúdo) e `possivel_repetida` (para revisão), sem apagar vagas;
- `careerlab serve-web`: tela privada somente leitura (vagas, nota e eixo de transição), só em 127.0.0.1;
- domínio canônico de perfil, vaga, decisão e matching;
- storage SQLite desacoplado por protocolo;
- schema SQLite versionado;
- perfil profissional versionado por hash;
- ingestão idempotente e fingerprint de oportunidades;
- fonte manual JSON;
- fonte Gupy (`careerlab source gupy`, API pública do portal, com --dry-run, limite de requisições e intervalo de 1 s);
- fontes Greenhouse e Lever (`careerlab source greenhouse|lever --empresa X`, APIs públicas dos quadros de vagas, com --dry-run, limite de 50 vagas e intervalo de 1 s);
- matching `baseline-v0` e `matching-v1.0`;
- ranking de oportunidades;
- persistência histórica de resultados de matching;
- CLI para perfil, vagas, score, ranking e decisão;
- `careerlab smoke` operacional sem rede;
- `careerlab health` com `PRAGMA quick_check`, validação de schema, SHA da release, Python e arquitetura;
- backup SQLite consistente pela API nativa de backup;
- restore com safety backup, janela sem writer e proteção contra WAL/SHM antigos;
- JSON Schemas;
- fixtures sintéticas;
- CI para Python 3.11, 3.12 e 3.13;
- `.gitattributes` para preservar LF nos artefatos Linux;
- documentação de arquitetura, segurança, privacidade, testes e implantação.

### Security

- dados operacionais, bancos locais e `data/private/` ignorados pelo Git;
- candidatura externa bloqueada por padrão no desenho arquitetural;
- credenciais e sessões excluídas explicitamente do escopo versionável;
- restauração de banco exige confirmação explícita;
- restore recusa banco em uso e não reaplica WAL/SHM do estado substituído.
