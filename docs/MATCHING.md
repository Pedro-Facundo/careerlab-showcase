# Matching

## Objetivo

O matching do CareerLab deve responder perguntas diferentes sem escondê-las em uma única nota opaca.

No estágio atual, o score principal representa principalmente aderência direta aos dados estruturados da vaga. A nota nunca substitui a leitura humana de uma oportunidade importante.

## baseline-v0

Motor inicial mantido como referência de regressão. Usa competências, cargo, localização e modalidade.

Não deve receber novas regras de negócio. Evoluções entram em versões novas.

## matching-v1.0

Dimensões e pesos padrão:

| Dimensão | Peso |
| --- | ---: |
| Competências obrigatórias | 30% |
| Competências desejáveis | 10% |
| Cargo | 20% |
| Localização | 10% |
| Modalidade | 10% |
| Senioridade | 10% |
| Idiomas | 10% |

Os pesos somam 100% e são validados pelo código.

A v1.0 permanece imutável como baseline histórico. O primeiro ciclo com seis vagas reais mostrou `aligned=2`, `underrated=4`, `overrated=0`.

## matching-v1.1

A v1.1 foi criada a partir do primeiro conjunto real de calibração. Ela mantém os mesmos pesos da v1.0 e corrige apenas problemas mecânicos observados.

Mudanças:

- normalização de títulos com remoção de níveis simples, pluralização relevante e sufixos geográficos conhecidos;
- localização hierárquica básica para Brasil;
- primeiro alias de skill explícito e auditável entre `Experiência Laboratorial` e `Rotina Laboratorial`;
- novo campo retrocompatível `language_requirements`, com nome e proficiência exigida;
- comparação conservadora de proficiência quando o requisito de nível estiver disponível.

A CLI expõe `--engine v1.1`, mas o default continua `v1`.

No primeiro conjunto real, a v1.1 passou de `2/6` para `5/6` casos alinhados sem perder os negativos de controle.

No segundo conjunto independente, v1.0 e v1.1 ficaram ambas em `6/10` casos alinhados. A v1.1 reduziu falsos negativos positivos de 4 para 3 e manteve zero falsos positivos entre os casos `low`, mas não superou claramente a v1.0 no total. Por isso, ainda não foi promovida a default.

## Limite descoberto na localização da v1.1

A validação independente mostrou que a localização hierárquica ficou permissiva demais.

Quando o perfil possui a preferência ampla `Brasil`, qualquer vaga brasileira recebe `location=100`, inclusive posições presenciais ou híbridas em outros estados.

Isso confunde conceitos diferentes:

- país em que a pessoa pode trabalhar;
- cidade ou região preferida;
- disponibilidade para viagens;
- disponibilidade para mudança de residência;
- trabalho remoto.

A próxima versão não deve tratar igualdade de país como match completo por padrão. A modalidade da vaga e a granularidade da localização precisam participar da leitura.

## Valor neutro

Quando uma dimensão não possui dados suficientes para comparação, o valor padrão é 50/100.

Isso evita premiar uma vaga como compatível apenas porque a informação está ausente e evita punição automática quando a fonte não forneceu determinado dado.

## Competências

A v1.0 usa correspondência normalizada exata.

A v1.1 mantém essa regra como padrão e permite apenas aliases explícitos, pequenos, versionados e cobertos por testes positivos e negativos. Não há inferência livre de sinônimos por LLM ou embeddings nesta etapa.

A validação independente mostrou que algumas vagas de implantação continuam com score baixo porque o perfil possui evidências transferíveis em projetos, mas não necessariamente a skill literal declarada. Isso não deve ser corrigido inventando equivalências no score direto.

## Cargo

Na v1.0, cargo alvo exato recebe 100 e os demais usam similaridade simples de tokens.

Na v1.1, antes da comparação são normalizados casos observados no primeiro dataset, como nível no final do título, pluralização de `Application/Applications` e alguns sufixos geográficos claros.

O segundo dataset revelou gaps adicionais de normalização em português, como `Especialista de Aplicação` e `Analista de Implantação`. Uma evolução pode tratar tradução/tokenização direta e preposições de forma explícita e testável, sem criar taxonomia aberta.

## Localização

A v1.0 usa igualdade exata.

A v1.1 reconhece compatibilidade básica de país e estado no Brasil, mas a regra de país amplo se mostrou permissiva demais no segundo dataset.

Disponibilidade para viagens não deve virar disponibilidade para relocação. Trabalho remoto também não deve ser tratado da mesma forma que vaga presencial em outra cidade ou estado.

## Senioridade

A senioridade é convertida em uma escala ordinal para produzir um score aproximado. Como trilhas de especialista e gestão nem sempre são equivalentes, esse componente deverá continuar sendo calibrado com vagas reais.

## Idiomas

A v1.0 verifica apenas se o idioma aparece no perfil.

A v1.1 mantém compatibilidade com `required_languages` e acrescenta `language_requirements` quando a fonte informa nível. A comparação de nível é propositalmente conservadora.

No segundo dataset, vagas com inglês fluente e idiomas adicionais permaneceram baixas quando o perfil não demonstrava esses requisitos, o que reforça a utilidade da mudança.

## Requisitos críticos e elegibilidade prática

Formação obrigatória, registro profissional, residência obrigatória, veículo próprio e anos de experiência em domínio específico ainda não participam do score de forma estruturada.

O segundo dataset mostrou que isso importa. A AFIP obteve aderência técnica `strong`, mas o julgamento humano permaneceu `review` porque registro profissional e logística presencial ainda precisam ser confirmados. A Maricondi permaneceu `low`, mas a dimensão de localização não representou corretamente a exigência de residência na região publicada.

Esses requisitos não devem ser transformados silenciosamente em filtros eliminatórios. Primeiro precisam existir como dados explícitos e auditáveis.

## Potencial de transição

O caso ASP/Fortive no primeiro dataset e os casos de implantação do segundo conjunto mostram que potencial de transição não é a mesma coisa que aderência direta.

Projetos pessoais, automação, integrações, saúde e competências transferíveis podem justificar revisar uma oportunidade mesmo quando os requisitos literais ainda são fracos.

Uma evolução futura deve separar pelo menos:

1. aderência direta;
2. elegibilidade ou restrições práticas;
3. potencial de transição sustentado por evidências.

Não somar evidências ao score principal apenas para elevar vagas de transição.

## Filtros eliminatórios

Na v1.0 e v1.1, somente preferências negativas explícitas do perfil eliminam uma vaga:

- empresa excluída;
- cargo excluído.

Uma skill, idioma ou requisito ausente é apresentado como gap e reduz score, mas não elimina silenciosamente a oportunidade.

## Faixas de recomendação

| Score | Faixa |
| --- | --- |
| 85 a 100 | `excellent` |
| 70 a 84,99 | `strong` |
| 55 a 69,99 | `review` |
| abaixo de 55 | `low` |
| filtro eliminatório | `eliminated` |

Essas faixas continuam iniciais e devem ser calibradas com feedback humano.

## Versionamento

Um resultado armazena `algorithm_version`. Reprocessar uma vaga com uma versão nova não apaga os resultados anteriores no storage.

Essa regra permite comparar mudanças de algoritmo e evita reinterpretar retroativamente uma decisão antiga como se tivesse sido produzida pelo modelo atual.
