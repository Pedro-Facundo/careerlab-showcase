# Inventário de evidências profissionais

## Objetivo

O CareerLab não deve tratar competências como uma lista sem contexto.

Uma competência pode ser relevante porque foi demonstrada em experiência profissional, projeto aplicado ao trabalho, projeto pessoal, formação ou certificação. O inventário de evidências preserva esse contexto para que matching, geração de currículo e preparação de entrevistas consigam distinguir declaração de habilidade de evidência concreta.

## Modelo

Cada `ProfessionalEvidence` registra:

- `title`: nome curto da evidência;
- `evidence_type`: origem funcional da evidência;
- `competencies`: competências demonstradas;
- `context`: problema, necessidade ou cenário;
- `action`: o que a pessoa efetivamente fez;
- `outcome`: resultado conhecido, sem inventar métricas;
- `transferable_to`: funções ou contextos para os quais a evidência pode ser transferível;
- `verification`: nível de confirmação disponível;
- `source_refs`: referências privadas opcionais para rastreabilidade.

Tipos suportados:

- `work_experience`
- `work_project`
- `personal_project`
- `education`
- `certification`
- `other`

Estados de verificação:

- `unverified`: ainda não revisado;
- `user_confirmed`: confirmado explicitamente pela pessoa;
- `source_supported`: sustentado por fonte documental;
- `observed`: observado diretamente no desenvolvimento ou operação de um projeto.

## Princípio de segurança factual

O CareerLab nunca deve transformar interpretação em fato.

Exemplos:

- "proatividade" pode ser inferida para narrativa somente quando existir uma evidência concreta que sustente a conclusão;
- uma tecnologia utilizada em projeto pessoal não deve ser apresentada como experiência profissional formal;
- resultado quantitativo só entra quando houver fonte ou confirmação;
- `transferable_to` é hipótese de aplicação profissional, não prova de experiência anterior naquele cargo.

## Regra de confiança testada

Coberta por `tests/test_evidence_confidence_ceiling.py` (dados sintéticos):

- evidência `personal_project` nunca conta como experiência formal: mesmo verificada, não remove o requisito de anos de experiência da vaga. O eixo de transição aplica os tetos `formal_experience_not_supported` e `personal_project_only`, e o requisito segue em `unresolved_constraints`. Só `work_experience` e `work_project` verificadas sustentam anos de experiência;
- evidência `unverified` (interpretação ou inferência) nunca conta como fato: é ignorada no eixo de transição, não altera o resultado de um perfil verificado e não produz `met` nem `unmet` na elegibilidade, que permanece `unknown`;
- projeto pessoal não satisfaz requisito de elegibilidade: só fatos explícitos e verificados (`user_confirmed`, `source_supported`, `observed`) contam.

## Privacidade

O modelo é versionado no GitHub, mas as evidências reais do usuário não são.

Conteúdo real deve permanecer em storage operacional privado. O GitHub pode conter apenas fixtures sintéticas, contratos e documentação sanitizada.

## Uso futuro no matching

A primeira versão apenas persiste e serializa evidências sem alterar o score de matching.

Evoluções posteriores poderão usar o inventário para:

1. explicar por que uma habilidade foi considerada aderente;
2. diferenciar habilidade declarada de habilidade evidenciada;
3. gerar exemplos concretos para currículo e entrevista;
4. identificar competências transferíveis para uma mudança de carreira;
5. reduzir falsos negativos quando a experiência relevante veio de projeto pessoal ou aplicado ao trabalho.

Qualquer impacto no score deve ser calibrado separadamente com vagas reais. A existência de uma evidência não deve aumentar pontuação de forma arbitrária.
