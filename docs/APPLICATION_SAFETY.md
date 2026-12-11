# Segurança de candidatura

## Estados distintos

`approved`, `application_prepared` e `applied` representam fatos diferentes.

- `approved`: o usuário quer seguir com a oportunidade;
- `application_prepared`: materiais foram preparados;
- `applied`: a candidatura foi efetivamente submetida.

Nenhuma transição deve ser inferida apenas porque a anterior ocorreu.

## Preparação de materiais

Conteúdo gerado pode reorganizar e enfatizar fatos do perfil canônico, mas não criar fatos novos.

## Submissão

A submissão externa permanece fora do núcleo atual. Quando existir, deverá ter:

- aprovação explícita;
- idempotência;
- registro da fonte;
- timestamp;
- resposta ou comprovante disponível;
- limite de frequência;
- mecanismo de desligamento.

## Falhas

Timeout ou erro ambíguo durante submissão não pode ser tratado automaticamente como falha segura para repetir. O sistema deve primeiro determinar se a ação pode ter sido concluída para evitar candidatura duplicada.
