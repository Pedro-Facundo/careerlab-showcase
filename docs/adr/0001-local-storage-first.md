# ADR 0001: Persistência local primeiro

Status: aceita

Data: 2026-09-07

## Contexto

O CareerLab precisa evoluir rapidamente sem ficar acoplado a qualquer serviço externo de infraestrutura. Ao mesmo tempo, o desenho deve permitir migrar para PostgreSQL quando a execução contínua em produção começar.

## Decisão

O MVP utilizará SQLite como persistência local de referência.

A camada de domínio não poderá depender diretamente de SQLite. A persistência será acessada por uma interface de repositório, permitindo adicionar posteriormente um adaptador PostgreSQL sem alterar matching, ingestão ou regras de negócio.

## Consequências

### Positivas

- execução local com apenas Python;
- testes rápidos e determinísticos;
- nenhuma credencial externa necessária para desenvolvimento;
- idempotência e constraints podem ser validadas antes da implantação;
- reduz o risco de acoplamento precoce à infraestrutura.

### Custos

- haverá um segundo adaptador quando migrarmos para PostgreSQL;
- recursos específicos de PostgreSQL não serão usados no núcleo inicial.

## Limite da decisão

SQLite é a referência para desenvolvimento e MVP local, não uma decisão definitiva de infraestrutura de produção.
