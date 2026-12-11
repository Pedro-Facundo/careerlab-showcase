# Segurança e privacidade

CareerLab manipulará currículo, histórico profissional, preferências de carreira e possivelmente informações de contato. Esses dados devem ser tratados como informações privadas por padrão.

## Princípios

### 1. Dados mínimos

Guardar somente o necessário para executar matching, preparar candidatura e acompanhar resultados.

### 2. Segredos fora do repositório

Nunca versionar:

- senhas;
- tokens;
- cookies de sessão;
- chaves de API;
- arquivos `.env` reais;
- credenciais de plataformas de emprego;
- documentos pessoais completos sem necessidade técnica explícita.

### 3. Logs seguros

Logs devem evitar:

- currículo completo;
- telefone;
- endereço;
- documentos;
- credenciais;
- conteúdo integral de formulários sensíveis.

Quando possível, registrar IDs internos, hashes ou resumos técnicos.

### 4. Separação entre fato e geração

O sistema pode reorganizar, resumir e selecionar informações profissionais já existentes, mas não pode inventar:

- cargo;
- empresa;
- tempo de experiência;
- formação;
- certificação;
- idioma;
- competência;
- resultado profissional;
- salário anterior;
- disponibilidade ou autorização que não tenha sido informada.

### 5. Automação externa

Cada fonte ou plataforma deverá ser avaliada individualmente antes de qualquer automação.

Critérios mínimos:

- termos de uso compatíveis;
- método de acesso permitido;
- limites de frequência;
- riscos de bloqueio;
- necessidade real da automação;
- possibilidade de desligamento imediato;
- ausência de armazenamento inseguro de sessão.

Candidatura automática não faz parte do MVP.

### 6. Aprovação humana

O padrão do projeto é `human in the loop`.

Uma oportunidade pode ser coletada, analisada e ter materiais preparados automaticamente, mas ações externas que representem o usuário devem exigir aprovação enquanto não existir uma integração explicitamente autorizada e segura.

### 7. Auditoria

Decisões importantes deverão registrar:

- ação;
- entidade afetada;
- data e hora;
- versão do algoritmo quando aplicável;
- origem da informação;
- resultado.

## Checklist antes de adicionar uma integração

- [ ] A fonte permite o tipo de acesso pretendido?
- [ ] Existe API ou feed oficial preferível a scraping?
- [ ] O conector funciona sem armazenar senha ou cookie no código?
- [ ] Há limite de frequência documentado?
- [ ] O conector é idempotente?
- [ ] É possível desligá-lo isoladamente?
- [ ] Falhas não interrompem o restante do pipeline?
- [ ] Dados coletados mantêm a origem rastreável?
- [ ] Existe teste com fixture antes de acessar a fonte real?

## Incidentes

Se qualquer segredo for commitado:

1. revogar ou rotacionar o segredo imediatamente;
2. remover o segredo do código;
3. revisar o histórico quando necessário;
4. verificar logs e integrações que possam ter utilizado a credencial;
5. registrar o incidente e a correção.
