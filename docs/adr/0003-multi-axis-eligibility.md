# ADR 0003: Elegibilidade como eixo separado da aderência direta

Status: proposta para primeiro incremento

Data: 2026-09-09

## Contexto

Os dois conjuntos reais de calibração mostraram que uma única nota mistura conceitos diferentes.

A `matching-v1.2` foi validada como melhor engine atual de aderência direta e passou a ser o padrão operacional. Ela não deve continuar recebendo regras de registro profissional, residência, veículo, CNH ou outras restrições práticas apenas para aproximar a nota dos rótulos humanos.

Casos como AFIP e Maricondi mostram que uma oportunidade pode ter boa aderência técnica e, ao mesmo tempo, possuir requisitos práticos ainda desconhecidos ou não atendidos.

## Decisão

Criar um eixo separado de elegibilidade.

O primeiro contrato usa três estados categóricos:

- `met`: existe fato confirmado no perfil e ele atende exatamente ao requisito estruturado;
- `unmet`: existe fato confirmado no perfil e ele contradiz o requisito estruturado;
- `unknown`: o fato não existe, ainda não foi confirmado ou a vaga não possui requisito estruturado suficiente para concluir.

A avaliação inicial não produz score numérico e não altera `matching-v1.2`.

O perfil recebe fatos estruturados de elegibilidade com `key`, `value`, nível de verificação e referências opcionais. A vaga recebe requisitos estruturados com `key`, `expected_value` e descrição opcional.

A comparação da versão inicial é deliberadamente conservadora: chave e valor são comparados por normalização textual determinística. Não há inferência semântica livre, embeddings ou LLM.

Fatos com `verification=unverified` não podem produzir `met` ou `unmet`; permanecem `unknown` até confirmação.

O estado geral segue a precedência:

1. qualquer requisito `unmet` torna o resultado geral `unmet`;
2. sem `unmet`, qualquer requisito `unknown` torna o resultado geral `unknown`;
3. somente quando todos os requisitos estruturados estão `met`, o resultado geral é `met`;
4. ausência de requisitos estruturados resulta em `unknown`, nunca em aprovação automática.

## Consequências

- `matching-v1.2` permanece estável como baseline de `direct_fit`;
- requisitos práticos deixam de precisar ser escondidos em pesos ou aliases do matching;
- dado ausente não é interpretado como requisito atendido;
- o CareerLab pode explicar qual requisito está `met`, `unmet` ou `unknown`;
- perfil e vaga continuam retrocompatíveis porque os novos campos são opcionais;
- resultados de elegibilidade ainda não são persistidos no primeiro incremento;
- nenhuma candidatura é bloqueada automaticamente apenas por este primeiro modelo sem uma política explícita posterior.

## Limites deste incremento

Não estão incluídos ainda:

- operadores diferentes de igualdade textual;
- hierarquia de localização ou distância dentro do eixo de elegibilidade;
- requisitos compostos do tipo "A ou B";
- validade temporal de registro, CNH ou certificações;
- inferência automática de requisitos a partir de texto livre;
- persistência histórica do resultado de elegibilidade;
- `transition_potential`;
- nota composta escondendo os eixos.

Essas evoluções devem ser adicionadas separadamente e cobertas por regressões antes de alterar comportamento operacional.
