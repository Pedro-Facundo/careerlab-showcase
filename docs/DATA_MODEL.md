# Modelo de dados inicial

Este documento descreve o modelo lógico mínimo da Fase 0. A implementação física poderá mudar quando a persistência for definida.

## candidate_profile

Fonte canônica dos dados profissionais usados pelo matching.

Campos iniciais:

- `id`
- `headline`
- `summary`
- `target_roles`
- `preferred_locations`
- `preferred_work_modes`
- `salary_expectation_min`
- `salary_expectation_currency`
- `created_at`
- `updated_at`

## experiences

- `id`
- `profile_id`
- `company`
- `role`
- `started_at`
- `ended_at`
- `current`
- `description`
- `achievements`
- `sector`

## skills

- `id`
- `profile_id`
- `name`
- `category`
- `level`
- `years_experience`
- `evidence`

A coluna `evidence` será importante para distinguir competências declaradas de competências apoiadas por histórico profissional.

## education

- `id`
- `profile_id`
- `institution`
- `course`
- `degree`
- `started_at`
- `ended_at`

## languages

- `id`
- `profile_id`
- `language`
- `level`
- `evidence`

## job_opportunities

Registro canônico da oportunidade.

- `id`
- `source`
- `external_id`
- `canonical_url`
- `title`
- `company`
- `location`
- `work_mode`
- `description_raw`
- `description_normalized`
- `published_at`
- `first_seen_at`
- `last_seen_at`
- `status`
- `fingerprint`

O `fingerprint` será usado para deduplicação quando a fonte não oferecer um identificador confiável.

## job_requirements

- `id`
- `job_id`
- `requirement_type`
- `value`
- `mandatory`
- `evidence_text`
- `confidence`

Tipos possíveis:

- skill
- education
- language
- experience
- location
- work_mode
- certification
- travel
- other

## match_results

Cada execução deve permanecer armazenada para permitir comparação entre versões do algoritmo.

- `id`
- `job_id`
- `profile_id`
- `algorithm_version`
- `total_score`
- `skills_score`
- `role_score`
- `location_score`
- `work_mode_score`
- `domain_score`
- `mandatory_requirements_passed`
- `matched_items`
- `missing_items`
- `reasons`
- `created_at`

## decisions

Feedback humano sobre a oportunidade.

- `id`
- `job_id`
- `decision`
- `reason`
- `created_at`

Decisões iniciais:

- approve
- ignore
- review_later

## applications

Criado somente depois de uma decisão de candidatura.

- `id`
- `job_id`
- `status`
- `applied_at`
- `channel`
- `notes`
- `created_at`
- `updated_at`

## application_artifacts

Registra exatamente qual material foi utilizado.

- `id`
- `application_id`
- `artifact_type`
- `version`
- `content_ref`
- `generated_at`
- `approved_at`

Tipos previstos:

- resume
- cover_letter
- intro_message
- form_answers

## source_runs

Auditoria de cada execução de coleta.

- `id`
- `source`
- `started_at`
- `finished_at`
- `status`
- `items_seen`
- `items_created`
- `items_updated`
- `duplicates`
- `error_summary`

## audit_events

Eventos relevantes para rastreabilidade.

- `id`
- `event_type`
- `entity_type`
- `entity_id`
- `metadata`
- `created_at`

## Regras de modelagem

1. Dados factuais do perfil não podem ser substituídos por texto gerado por IA.
2. O texto original da vaga deve permanecer disponível para auditoria.
3. Uma reanálise cria novo `match_result`; não sobrescreve o anterior.
4. Decisões humanas devem permanecer separadas da nota calculada.
5. Cada candidatura deve apontar para os materiais realmente utilizados.
6. Dados temporários de coleta não devem conter credenciais ou cookies de sessão.
