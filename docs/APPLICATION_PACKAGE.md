# Pacote de candidatura (etapa 1)

Para cada vaga escolhida, o CareerLab prepara um pacote e o dono aprova. Esta etapa **não envia nada**; LinkedIn nunca entra em envio automático.

## O que o pacote tem

- Currículo ajustado: só fatos do perfil, reordenados pela vaga (experiências que casam com mais palavras-chave primeiro, competências que a vaga pede em destaque). Nada de ano, cargo, resultado ou habilidade inventados.
- Palavras-chave da vaga: cobertas (com a origem no perfil), as que faltam e uma nota ATS simples (cobertura de palavras-chave, geral e das obrigatórias). Palavra que falta não entra no currículo.
- Carta de apresentação e respostas comuns, por modelo de texto preenchido com fatos do perfil; campo sem fato vira `[preencher]`.
- Cada afirmação traz a origem (`experiences[i]`, `evidence[j] (user_confirmed)`, `skills`...).

## Regras de confiança

- Evidência `unverified` é ignorada (não conta como fato).
- Projeto pessoal fica em seção própria e nunca vira experiência formal; não supre requisito de anos (a vaga gera aviso).
- Competências em `skills` contam como "declaradas no perfil" e aparecem rotuladas assim.
- Experiências e formação do perfil são tratadas como registro canônico (o modelo não tem campo de verificação para elas).

## Status

`rascunho` -> `aguardando_aprovacao` -> `aprovado` -> `enviado_manual`; `descartado` a partir de qualquer um dos três primeiros. Cada mudança fica num histórico de eventos.

## Comandos

```bash
careerlab package build --vaga ID     # gera o rascunho (idempotente: mesmas entradas, mesmo pacote)
careerlab package show --vaga ID [--json]
careerlab package submit --vaga ID    # rascunho -> aguardando aprovação
careerlab package approve --vaga ID   # só a partir de aguardando aprovação
careerlab package discard --vaga ID [--motivo ...]
careerlab package sent --vaga ID      # registra que VOCÊ enviou manualmente
```

`--vaga` aceita o fingerprint ou um prefixo único de 8+ caracteres. Se perfil ou vaga mudarem, `build` cria uma nova versão e preserva as anteriores.

## Armazenamento

Schema 4 (migração aditiva a partir do 3): tabelas `application_packages` (conteúdo em JSON, hashes de perfil/vaga/conteúdo, versão, status) e `application_package_events` (histórico). Não altera dados existentes.

## Tela privada

`/pacote/<fingerprint>` mostra o pacote só para leitura (link na página da vaga). Lacuna registrada: o projeto não tem POST protegido (a tela responde 405 a POST e a autenticação vem do gateway), então aprovar e descartar são pela CLI. Um botão exigiria definir proteção contra CSRF.

## Fora desta fatia

LLM para redação, edição dos campos `[preencher]`, envio (manual ou automático) e geração de arquivo PDF/DOCX.
