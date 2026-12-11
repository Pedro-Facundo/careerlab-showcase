# Modelo de privacidade

## Classes de dados

### Classe A: pública ou sintética

Pode entrar no Git:

- código;
- documentação;
- schemas;
- fixtures sintéticas;
- nomes fictícios de empresas e vagas;
- exemplos sem dados pessoais reais.

### Classe B: profissional privada

Não deve entrar no Git, mesmo com repositório privado:

- currículo real;
- histórico profissional detalhado quando não for necessário para código;
- telefone e e-mail pessoal;
- preferências salariais privadas;
- avaliações e notas pessoais sobre empresas;
- versões de documentos de candidatura.

Destino padrão: storage operacional ou `data/private/` local.

### Classe C: credenciais e sessão

Nunca entra no Git nem em fixtures:

- senhas;
- tokens;
- cookies;
- chaves de API;
- refresh tokens;
- sessão de navegador;
- credenciais de e-mail ou portais.

Destino: mecanismo de segredos definido na implantação.

## Princípio de minimização

O CareerLab só deve armazenar o que for necessário para descoberta, matching, candidatura ou inteligência de carreira.

## Logs

Logs operacionais devem preferir IDs, fingerprints, nome da fonte e contagens. Descrição integral de vaga e conteúdo de currículo não devem ser escritos em log por padrão.

## IA

Quando um modelo de IA for usado futuramente, a chamada deverá receber somente o subconjunto de dados necessário para a tarefa. A saída gerada nunca substitui a fonte factual do perfil.

## Exclusão e exportação

Antes da primeira versão de produção deverão existir procedimentos documentados para:

- exportar o perfil canônico;
- exportar histórico de oportunidades e decisões;
- excluir o storage operacional;
- revogar credenciais de conectores;
- remover documentos de candidatura gerados.
