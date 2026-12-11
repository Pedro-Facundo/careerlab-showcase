# Arquitetura

## Objetivo arquitetural

Separar claramente coleta, persistência, análise, decisão humana e ações externas. Nenhum coletor decide sozinho que uma vaga é boa, e nenhum módulo de matching realiza candidatura por conta própria.

O núcleo deve continuar executável sem qualquer serviço externo ou portal de empregos. Infraestrutura e integrações entram por adaptadores.

## Componentes

### 1. Domain

Entidades canônicas independentes de infraestrutura:

- `CandidateProfile`;
- `Experience`;
- `Education`;
- `Language`;
- `JobOpportunity`;
- `MatchResult`;
- `OpportunityDecision`;
- enums de modalidade, senioridade, vínculo e estados.

### 2. Profile

O perfil profissional é a fonte factual usada pelo matching e futuramente pelos materiais de candidatura.

O storage local mantém versões imutáveis identificadas por hash. Dados profissionais reais devem ficar fora do Git.

O schema de intercâmbio está em `schemas/profile.schema.json`.

### 3. Sources

Cada conector implementa o contrato `JobSource` e produz `JobOpportunity`.

Conectores não conhecem matching, decisão ou candidatura. Um conector pode ser desligado sem afetar o restante do sistema.

A primeira fonte implementada é `ManualJSONSource`, usada para testes e importação controlada.

### 4. Pipeline

Responsável pela entrada e identidade das oportunidades.

Já implementado:

- normalização textual;
- canonicalização de URL;
- fingerprint determinístico;
- ingestão idempotente;
- preservação da fonte e do identificador externo.

Próximas capacidades:

- extração de requisitos a partir de texto bruto;
- classificação de senioridade;
- inferência de modalidade;
- normalização de empresa, localização e salário;
- deduplicação semântica entre fontes diferentes.

### 5. Matching

Existem dois motores:

- `baseline-v0`: referência simples mantida para comparação;
- `matching-v1.0`: score multidimensional explicável.

O v1 considera competências obrigatórias, competências desejáveis, cargo, localização, modalidade, senioridade e idiomas. Pesos e dimensões são explícitos e testáveis.

Filtros eliminatórios atuais são apenas exclusões expressas pelo perfil, como empresa ou cargo bloqueado. Ausência de skill ou idioma reduz score e aparece como gap, mas não elimina silenciosamente uma oportunidade.

### 6. Ranking e decisão

`rank_opportunities` ordena oportunidades pelo resultado do matching e mantém eliminadas ao final.

Decisões humanas são armazenadas separadamente do score. Isso preserva duas informações diferentes:

- avaliação objetiva do algoritmo naquele momento;
- preferência ou decisão real do usuário.

Essa separação será essencial para aprendizado por feedback sem tornar o score opaco.

### 7. Applications

Ainda não implementado.

Será responsável por preparar materiais sem alterar o histórico profissional factual:

- selecionar experiências relevantes;
- adaptar resumo profissional;
- priorizar competências;
- gerar mensagem ou carta de apresentação;
- sugerir respostas para formulários;
- registrar versão utilizada em cada candidatura.

Regra essencial: nunca inventar experiência, formação, certificação, idioma ou resultado profissional.

### 8. Intelligence

Ainda não implementado.

Usará o histórico para produzir inteligência de carreira, incluindo competências recorrentes, cargos adjacentes, empresas, gaps de alto impacto e métricas do funil de candidatura.

### 9. Notifications

Ainda não implementado.

Canais possíveis: interface web, e-mail, WhatsApp e resumo agendado. A entrega será um adaptador e não uma dependência do núcleo.

## Fluxo atual

```text
[Profile JSON]
      |
      v
[Profile Versioning] ----------+
                               |
[Job Source]                    |
      |                         |
      v                         |
[Canonical Job]                 |
      |                         |
      v                         |
[Fingerprint + Ingestion]       |
      |                         |
      v                         |
[SQLite Repository]             |
      |                         |
      +-------------> [Matching v1]
                           |
                           v
                    [Match Result]
                           |
                           +--> persistência versionada
                           +--> ranking
                           +--> decisão humana
```

## Persistência

Decisão registrada no ADR 0001:

- SQLite é a implementação de referência para desenvolvimento e MVP local;
- o domínio depende do contrato `CareerRepository`, não de SQLite;
- um adaptador PostgreSQL poderá ser adicionado quando o CareerLab for executado continuamente em produção.

Tabelas locais atuais:

- `profile_versions`;
- `opportunities`;
- `match_results`;
- `opportunity_decisions`.

## Fronteira com a execução contínua

O ambiente de execução contínua é um alvo de implantação, não parte do domínio. A passagem para ele deve acontecer depois que o núcleo local estiver verde e reproduzível.

Na implantação serão decididos:

- diretório e usuário do serviço;
- forma de execução contínua;
- banco de produção;
- scheduler;
- gestão de segredos;
- backup;
- observabilidade;
- conectores externos habilitados.

## Requisitos não funcionais

- idempotência na ingestão;
- histórico de alterações;
- deduplicação determinística quando possível;
- logs sem exposição desnecessária de dados pessoais;
- reprocessamento com novas versões do algoritmo;
- score versionado e explicável;
- separação entre dado factual e conteúdo gerado;
- human in the loop antes de ação externa;
- conectores substituíveis e isolados;
- testes sem dependência de rede.
