# ADR 0004: Remediação não altera o estado atual de elegibilidade

Status: proposta para `eligibility-v0.2`

Data: 2026-09-09

## Contexto

O primeiro `profile-v2` privado e os primeiros casos reais de elegibilidade mostraram uma diferença importante entre duas perguntas:

1. o requisito está atendido agora?
2. existe uma forma explícita e verificável de regularizar esse requisito antes da contratação?

`eligibility-v0.1` responde corretamente à primeira pergunta com `met`, `unmet` e `unknown`. Porém, um caso real mostrou que `unmet` sozinho não distingue um bloqueio sem solução conhecida de um requisito atualmente não atendido que possui uma ação de regularização já confirmada.

Os detalhes privados que motivaram essa decisão permanecem fora do Git.

## Decisão

Preservar o estado principal de elegibilidade e adicionar uma dimensão separada de remediação por requisito.

O requisito continua produzindo um dos estados:

- `met`;
- `unmet`;
- `unknown`.

Quando o estado principal for `unmet`, `eligibility-v0.2` pode avaliar um contrato opcional de remediação e produzir:

- `not_applicable`: o requisito não possui contrato explícito de remediação;
- `available`: existe fato confirmado que atende à condição de remediação;
- `unavailable`: existe fato confirmado que contradiz a condição de remediação;
- `unknown`: o contrato existe, mas falta fato confirmado suficiente.

`unmet + available` continua sendo `unmet`. A remediação não converte o estado atual em `met`.

## Contrato de dados

`EligibilityRequirement` recebe dois campos opcionais que devem aparecer juntos:

- `remediation_fact_key`;
- `remediation_expected_value`.

A engine só avalia esses campos quando o requisito principal estiver `unmet`.

A informação de remediação vem dos mesmos `EligibilityFact` do perfil e obedece ao mesmo contrato de verificação. Fato `unverified` não produz `available` nem `unavailable`.

## Consequências

- o CareerLab consegue distinguir bloqueio atual de possibilidade de regularização sem falsificar elegibilidade;
- o estado geral continua conservador e compatível com a precedência definida no ADR 0003;
- `matching-v1.2` permanece completamente separado;
- `eligibility-v0.1` permanece disponível como regressão histórica;
- a nova semântica continua determinística e auditável, sem LLM ou inferência por texto livre;
- o contrato de vaga permanece retrocompatível porque os novos campos são opcionais.

## Limites

Este incremento não define:

- prazo, custo ou dificuldade da remediação;
- garantia de que a regularização será concluída;
- remediação composta por múltiplas ações;
- validade temporal de fatos;
- persistência histórica do eixo;
- política automática de candidatura;
- composição com `transition_potential`.

Esses temas exigem decisões separadas e evidência própria.
