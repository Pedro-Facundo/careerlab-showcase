# Feedback humano

## Separação obrigatória

O CareerLab mantém duas camadas independentes:

- `MatchResult`: o que o algoritmo concluiu com os dados disponíveis;
- `OpportunityDecision`: o que o usuário decidiu.

Feedback nunca deve reescrever retroativamente o resultado original.

## Sinais futuros

Decisões podem gerar sinais como:

- aprovação recorrente de determinado cargo;
- rejeição recorrente de empresa ou segmento;
- preferência por modalidade;
- tolerância a deslocamento;
- aceitação de cargo adjacente;
- gap considerado aceitável ou impeditivo.

## Aprendizado seguro

O feedback pode ajustar ranking ou preferências, mas a camada aprendida deve permanecer separada das dimensões objetivas para que seja possível explicar por que uma vaga foi recomendada.
