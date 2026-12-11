# ADR 0007: transition-v0.2 corrige representação sem aumentar permissividade por peso

Status: proposto para implementação de `transition-v0.2`

Data: 2026-09-10

## Contexto

A primeira rodada real de `transition-v0.1` passou nas 9 regressões sintéticas, preservou o banco e não produziu atalhos evidentes. Porém, 13 de 16 vagas reais ficaram em `weak` e nenhuma ficou em `supported`.

A leitura dos resultados mostrou que vários casos de implantação, suporte e aplicação ficaram baixos por falhas de representação estrutural, não por falta de peso.

Dois padrões apareceram com clareza:

1. títulos de cargo com qualificadores adicionais podem deixar de corresponder à direção profissional declarada;
2. competências equivalentes escritas de formas diferentes podem deixar de formar `skill_bridge`.

A v0.2 deve corrigir esses dois pontos sem relaxar os tetos de segurança da v0.1.

## Decisão

Criar `transition-v0.2` como nova engine, preservando `transition-v0.1` imutável.

Os pesos permanecem os mesmos da v0.1:

```text
skill_bridge 55%
role_bridge 30%
direction 15%
```

As bandas também permanecem:

```text
supported >= 70
review >= 45 e < 70
weak < 45
unknown sem evidência admissível
```

Nenhum threshold será reduzido nesta versão.

## Núcleo do cargo

A v0.2 pode comparar tanto o título completo quanto um núcleo conservador do cargo.

O núcleo pode ser extraído apenas quando existir um separador explícito de qualificador:

```text
" | "
" - "
```

Exemplos:

```text
Implementation Analyst - Hospital Platform
=> Implementation Analyst

Biomedical Analyst | South Region
=> Biomedical Analyst
```

O algoritmo usa a melhor compatibilidade entre título completo e núcleo.

Essa regra serve para remover qualificadores depois do cargo, não para reescrever o cargo.

## Modificadores comerciais protegidos

Termos comerciais não podem desaparecer durante a extração do núcleo nem ser tratados como detalhe irrelevante.

Lista inicial protegida:

```text
sales
vendas
comercial
commercial
pre-sales
presales
pre venda
pre vendas
```

Se um lado da comparação contém um modificador comercial protegido e o outro não contém nenhum, a compatibilidade de função é zero.

Isso impede que `Sales Application Specialist` seja classificado automaticamente como `Application Specialist` primário apenas porque compartilha palavras do título.

A regra vale para `direction` e `role_bridge`.

## Equivalências conservadoras de competência

A v0.2 continua sem similaridade aberta.

Serão aceitos apenas grupos explícitos e pequenos de equivalência. A primeira lista é:

### Solução de problemas

```text
troubleshooting
problem solving
solução de problemas
resolução de problemas
```

### Treinamento de clientes e usuários

```text
client training
customer training
user training
treinamento de clientes
treinamento de usuários
```

`treinamento` isolado não entra automaticamente nesse grupo.

### Relacionamento e interface com clientes

```text
client relationship
customer relationship
customer relations
relacionamento com clientes
interface com clientes
relacionamento b2b
```

Esse grupo representa interação profissional com cliente e não prova venda, suporte técnico ou implantação.

### Experiência e rotina de laboratório clínico

```text
laboratory experience
laboratory routine
clinical laboratory
clinical laboratory experience
experiência laboratorial
rotina laboratorial
laboratório clínico
laboratório de análises clínicas
```

Esse grupo não equivale a domínio especializado como HPLC, NGS, PCR, hemoterapia ou imuno-hematologia.

### Suporte técnico bilingue

```text
technical support
suporte técnico
```

### Suporte de aplicações bilingue

```text
application support
applications support
suporte de aplicações
suporte de aplicação
```

Os dois grupos de suporte permanecem distintos.

## Competências que não podem ser generalizadas

A v0.2 congela explicitamente algumas não equivalências:

```text
automação != automação industrial
automação != automação hospitalar
implementação != parametrização
implementação != configuração de sistemas
laboratório clínico != HPLC
laboratório clínico != NGS
laboratório clínico != PCR
suporte técnico != manutenção corretiva
suporte técnico != eletrônica
```

Essas restrições evitam que um alias genérico vire atalho para especialidade técnica.

## Deduplicação após aliases

A deduplicação passa a ocorrer pelo identificador canônico do grupo de equivalência.

Se duas evidências usam `troubleshooting` e `solução de problemas`, elas representam a mesma competência para cobertura e contam uma única vez.

Entre sinais equivalentes, continua valendo o sinal de maior força.

## Tetos preservados

Todos os tetos da v0.1 permanecem:

- `personal_project_only`;
- `no_structured_skill_bridge`;
- `outside_declared_direction`;
- `formal_experience_not_supported`;
- `language_requirement_unmet`.

Nenhum teto é removido nesta versão.

A única forma de deixar de aplicar `no_structured_skill_bridge` é existir uma ponte estruturada reconhecida por igualdade normalizada ou por um grupo explícito de equivalência.

## Regressões obrigatórias antes da engine

As fixtures de v0.2 precisam existir e ser mergeadas antes do código da engine.

Elas devem provar pelo menos:

1. qualificador após hífen não apaga o núcleo de uma função de implantação;
2. qualificador após pipe não apaga o núcleo de uma função laboratorial;
3. `sales` continua protegido e impede promoção automática para função técnica primária;
4. `troubleshooting` equivale a `solução de problemas`;
5. `client training` equivale a `treinamento de usuários`;
6. rotina laboratorial equivale a experiência de laboratório clínico;
7. `automação` não equivale a `automação industrial`;
8. `implementação` não equivale a `parametrização`;
9. laboratório clínico não cobre HPLC;
10. aliases equivalentes continuam deduplicados.

As 9 regressões de v0.1 continuam obrigatórias e devem permanecer verdes.

## Invariantes

`transition-v0.2` não pode:

- alterar `matching-v1.2`;
- alterar `eligibility-v0.2`;
- alterar schema SQLite 2;
- usar LLM, embeddings ou rede;
- ajustar pesos ou thresholds para elevar casos específicos;
- adicionar aliases por empresa ou vaga real;
- transformar projeto pessoal em experiência formal;
- apagar gaps obrigatórios;
- fazer um modificador comercial desaparecer durante normalização;
- persistir automaticamente resultados reais durante calibração.

## Critério de promoção

A v0.2 só poderá ser promovida após comparação v0.1 x v0.2 nas mesmas 16 vagas reais, sem persistência.

O objetivo não é aumentar a quantidade de `review` ou `supported` por si só.

A versão será considerada melhor somente se recuperar pontes defensáveis, manter os controles negativos baixos e continuar explicando quais competências ficaram sem cobertura.
