# ADR 0002: Aprovação humana como fronteira de segurança

Status: aceita

Data: 2026-09-07

## Contexto

O CareerLab poderá pesquisar, classificar e preparar materiais de candidatura. Portais de emprego têm regras diferentes para automação, e candidaturas em massa podem prejudicar a qualidade do reposicionamento ou até violar termos de uso.

## Decisão

O núcleo do CareerLab poderá automatizar integralmente coleta, normalização, deduplicação, matching, ranking, geração de materiais e acompanhamento interno.

A submissão externa de uma candidatura permanecerá bloqueada por padrão e exigirá aprovação humana explícita. Um conector futuro só poderá enviar candidatura automaticamente quando houver autorização do usuário e a integração utilizada permitir esse comportamento de forma sustentável.

## Consequências

- nenhum conector de coleta recebe automaticamente permissão de candidatura;
- credenciais de plataformas externas ficam fora do domínio e do repositório;
- a decisão `approved` não significa `applied`;
- toda transição para `applied` deve registrar origem e momento da confirmação.
