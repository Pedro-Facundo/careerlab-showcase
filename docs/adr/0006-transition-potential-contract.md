# ADR 0006: Potencial de transição usa evidência transferível explícita

Status: aceito para implementação de `transition-v0.1`

Data: 2026-09-09

## Contexto

O CareerLab já separa aderência direta (`matching-v1.2`) de elegibilidade prática (`eligibility-v0.2`). Os testes reais mostraram um terceiro caso que não cabe em nenhum dos dois eixos: uma oportunidade pode ter aderência literal baixa, mas ainda representar uma transição plausível quando existem evidências concretas de competências transferíveis.

Esse eixo não pode corrigir artificialmente o matching. Também não pode transformar projeto pessoal em experiência profissional formal, apagar requisitos obrigatórios ou usar similaridade opaca de linguagem como justificativa.

A persistência genérica em `axis_results` já está operacional no schema SQLite 2 e será reutilizada.

## Decisão

Criar um eixo independente chamado `transition_potential`.

A primeira engine será `transition-v0.1` e deverá ser determinística, explicável e sem rede.

O resultado terá dois níveis de leitura:

```text
score: 0..100 ou null
band: supported | review | weak | unknown
```

`score=null` é usado quando não existe evidência admissível suficiente para calcular potencial. `unknown` não é equivalente a `weak`.

O score não é recomendação de candidatura e não substitui `direct_fit` ou `eligibility`.

## Fontes admissíveis

A v0.1 usa somente estruturas já explícitas no domínio:

Do perfil:

- `ProfessionalEvidence.competencies`;
- `ProfessionalEvidence.transferable_to`;
- `ProfessionalEvidence.verification`;
- `ProfessionalEvidence.evidence_type`;
- `role_preferences`;
- `target_roles`;
- `languages`, apenas para detectar um gap explícito de idioma.

Da vaga:

- `title`;
- `required_skills`;
- `preferred_skills`;
- `language_requirements`;
- `min_years_experience`.

Ficam fora da v0.1:

- localização;
- modalidade de trabalho;
- remuneração;
- requisitos de elegibilidade;
- inferência semântica por LLM ou embeddings;
- cálculo de senioridade técnica a partir de cargo atual;
- inferência de anos de experiência por competência.

## Confiança da evidência

`verification` controla confiança, não aderência.

Fatores iniciais:

```text
observed         1.00
source_supported 0.95
user_confirmed   0.85
unverified       0.00
```

Evidência `unverified` não aumenta o score e deve aparecer como ignorada na explicação quando for relevante ao alvo.

## Tipo de evidência

O tipo da evidência limita a força máxima de um sinal transferível:

```text
work_experience  1.00
work_project     0.90
certification    0.80
education        0.75
personal_project 0.55
other            0.50
```

O fator do sinal é o produto de confiança de verificação e tipo de evidência.

Esses números são uma hipótese inicial de calibração. Eles não representam probabilidade estatística e precisam permanecer versionados.

## Unidade de análise

A unidade mínima é um sinal transferível deduplicado.

Um sinal nasce de uma `ProfessionalEvidence` admissível e precisa ter pelo menos uma competência declarada. O sinal pode sustentar:

1. uma competência estruturada da vaga, por igualdade após normalização textual conservadora;
2. uma ponte de função, quando um item de `transferable_to` é compatível com o título da oportunidade pela mesma normalização estrutural conservadora usada no matching de cargos.

Similaridade de título sozinha nunca é suficiente. É necessário existir uma evidência com competências concretas.

Não haverá expansão semântica aberta na v0.1. Sinônimos não declarados continuam gaps.

## Deduplicação

Competências equivalentes após normalização contam uma única vez.

Quando mais de uma evidência sustenta a mesma competência, a v0.1 conserva o sinal de maior força e mantém as demais apenas como referências explicativas. Repetir a mesma competência em várias evidências não pode aumentar cobertura.

## Dimensões iniciais do score

Quando existe pelo menos um sinal admissível, o score combina três dimensões:

```text
skill_bridge     55%
role_bridge      30%
direction        15%
```

### `skill_bridge`

Mede cobertura das competências estruturadas da vaga por competências de evidência, ponderada pela força do melhor sinal deduplicado.

Competências obrigatórias têm peso 2 e desejáveis peso 1.

Se a vaga não possui skills estruturadas, essa dimensão não cria cobertura positiva por suposição.

### `role_bridge`

Mede a melhor ponte explícita entre `transferable_to` e o título da oportunidade, ponderada pela força da evidência correspondente.

Um `transferable_to` sem competências concretas não gera ponte.

### `direction`

Usa somente a direção de carreira já declarada. O melhor tier compatível com o título da vaga produz:

```text
primary     100
adjacent     85
development  65
fallback     20
sem match     0
```

Essa dimensão sozinha não cria potencial positivo.

## Bandas

Faixas iniciais:

```text
supported >= 70
review    >= 45 e < 70
weak       < 45
unknown    sem evidência admissível
```

`band` descreve a força da hipótese de transição, não a chance de contratação.

## Tetos de segurança

A v0.1 aplica tetos após o score bruto.

### Somente projeto pessoal

Se todos os sinais que sustentam o resultado vêm de `personal_project`, o máximo é `review`.

Projeto pessoal pode demonstrar competência transferível, mas não pode produzir sozinho a leitura `supported`.

### Nenhuma skill da vaga coberta

Se a vaga possui `required_skills` ou `preferred_skills` e nenhuma delas é coberta por evidência admissível, o máximo é `weak`, mesmo que exista `transferable_to` parecido com o título.

### Direção não declarada

Se o cargo não corresponde a `target_roles` nem a `role_preferences`, o máximo é `review`.

Isso impede que coincidências genéricas produzam potencial alto fora da direção profissional definida.

### Experiência formal explícita

Se `min_years_experience > 0` e todos os sinais de suporte vêm apenas de `personal_project`, `education`, `certification` ou `other`, o máximo é `review`.

O requisito de anos continua visível como gap. A engine não infere anos de experiência por competência.

### Idioma explicitamente não atendido

Quando uma exigência estruturada de idioma é claramente não atendida pelo perfil, o máximo é `review`.

O gap de idioma continua explícito. O eixo de transição não o converte em requisito atendido.

## Payload mínimo

`transition-v0.1` deverá retornar e persistir pelo menos:

```text
algorithm_version
score
band
dimension_scores
matched_competencies
unmatched_required_skills
role_bridge_targets
direction_tier
supporting_evidence
ignored_evidence
ceiling_reasons
unresolved_constraints
reasons
```

Cada item de `supporting_evidence` deve permitir rastrear:

- título da evidência;
- tipo;
- verificação;
- competências usadas;
- `transferable_to` usado, quando houver;
- força aplicada ao sinal.

## Invariantes

`transition-v0.1` não pode:

- alterar `matching-v1.2`;
- alterar `eligibility-v0.2`;
- marcar skill ausente como atendida no direct fit;
- marcar requisito de elegibilidade como atendido;
- converter projeto pessoal em experiência formal;
- usar quantidade de evidências redundantes como bônus;
- usar LLM, embeddings ou rede;
- produzir `supported` somente por semelhança de título;
- esconder gaps críticos no payload final.

## Regressões congeladas antes do algoritmo

As fixtures sintéticas em `tests/fixtures/transition_v0_1_contract.json` fazem parte desta decisão e devem existir antes da implementação da engine.

Elas cobrem:

- ponte de implementação sustentada por projeto de trabalho;
- função adjacente de aplicação sustentada por experiência profissional;
- teto para projeto pessoal;
- domínio técnico especializado sem cobertura;
- evidência apenas `unverified`;
- deduplicação de competência repetida;
- requisito formal de experiência com suporte apenas pessoal;
- gap explícito de idioma;
- oportunidade fora da direção declarada.

Nenhuma fixture contém dados privados reais.

## Consequências

O CareerLab poderá mostrar, por exemplo:

```text
direct_fit=low
eligibility=unknown
transition_potential=review
```

sem reinterpretar o direct fit e sem declarar que a pessoa já exerceu formalmente a função.

A v0.1 tende a ser conservadora. Casos com descrições pobres ou competências não estruturadas podem ficar `unknown` ou `weak` até que o pipeline de vagas produza dados melhores.

## Próximo passo

Implementar `transition-v0.1` somente depois de as fixtures de contrato e seus testes estruturais passarem no CI. A engine deverá satisfazer essas regressões sem modificar as duas engines já estáveis.