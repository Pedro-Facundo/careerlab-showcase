# Threat model inicial

## Ativos a proteger

- perfil profissional real;
- currículo e materiais de candidatura;
- histórico de decisões;
- credenciais de fontes externas;
- banco operacional;
- reputação e contas do usuário em plataformas de emprego.

## Ameaças principais

### Vazamento de credenciais

Mitigação: nenhum segredo no Git, fixtures ou logs; gestão de segredos definida na implantação.

### Exposição de dados profissionais privados

Mitigação: `data/private/` e bancos ignorados; fixtures sintéticas; minimização de dados em logs e chamadas futuras a modelos.

### Candidatura indevida ou duplicada

Mitigação: ação externa separada; aprovação humana padrão; idempotência e logs obrigatórios antes de qualquer automação de submissão.

### Bloqueio de conta em plataforma

Mitigação: avaliação de fonte, preferência por APIs/feeds/alertas legítimos e rejeição de mecanismos que dependam de burlar proteções.

### Corrupção de ranking por dados ruins

Mitigação: preservar fonte original, neutralidade quando dado está ausente, score explicável e dataset de calibração antes de regras mais inteligentes.

### Dependência de um único portal

Mitigação: contrato de conectores isolado e formato canônico independente da fonte.

### Alteração silenciosa do algoritmo

Mitigação: `algorithm_version` em cada resultado e histórico de MatchResult.
