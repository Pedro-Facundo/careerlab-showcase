# Elegibilidade

## Papel do eixo

Elegibilidade responde a uma pergunta diferente do `matching-v1.2`.

O matching continua medindo aderência direta. Elegibilidade descreve requisitos práticos ou obrigatórios que precisam estar explicitamente representados para que o CareerLab possa dizer se foram atendidos.

Esse eixo é categórico e não altera a nota do matching.

## Estados principais

- `met`: fato confirmado no perfil atende ao requisito estruturado;
- `unmet`: fato confirmado no perfil contradiz o requisito estruturado;
- `unknown`: não há dado suficiente ou o fato ainda não foi confirmado.

Sem requisitos estruturados na vaga, o resultado geral é `unknown`.

A precedência é conservadora:

1. qualquer `unmet` torna o resultado geral `unmet`;
2. sem `unmet`, qualquer `unknown` torna o resultado geral `unknown`;
3. somente todos os requisitos em `met` produzem estado geral `met`.

## `eligibility-v0.1`

A v0.1 é a primeira engine operacional do eixo.

Exemplo de fato no perfil:

```json
{
  "eligibility_facts": [
    {
      "key": "professional_registration",
      "value": "active",
      "verification": "user_confirmed"
    }
  ]
}
```

Exemplo de requisito na vaga:

```json
{
  "eligibility_requirements": [
    {
      "key": "professional_registration",
      "expected_value": "active",
      "description": "Registro profissional ativo"
    }
  ]
}
```

Fatos `unverified` não produzem `met` nem `unmet`.

A comparação é determinística por normalização textual. A engine não extrai exigências automaticamente do texto livre.

## `eligibility-v0.2`

A v0.2 preserva os estados principais e adiciona uma dimensão opcional de remediação para requisitos atualmente `unmet`.

A remediação não muda o estado atual do requisito. Um requisito pode ser:

```text
state=unmet
remediation=available
```

sem virar `met`.

Estados de remediação:

- `not_applicable`: não há contrato explícito de remediação;
- `available`: fato confirmado atende à condição de remediação;
- `unavailable`: fato confirmado contradiz a condição de remediação;
- `unknown`: existe contrato, mas não há fato confirmado suficiente.

Contrato de vaga:

```json
{
  "eligibility_requirements": [
    {
      "key": "professional_registration",
      "expected_value": "active",
      "remediation_fact_key": "professional_registration_reactivation",
      "remediation_expected_value": "available"
    }
  ]
}
```

Os campos `remediation_fact_key` e `remediation_expected_value` devem ser usados juntos. A engine só avalia remediação quando o requisito principal estiver `unmet`.

Fatos de remediação obedecem ao mesmo contrato de verificação dos demais fatos de elegibilidade. Dado ausente ou `unverified` não produz `available`.

`eligibility-v0.1` permanece disponível como regressão histórica enquanto a v0.2 é validada.

## Limites atuais

Ainda não há:

- score numérico de elegibilidade;
- persistência histórica do eixo;
- operadores `or`, faixa, data de validade ou distância;
- estimativa de prazo, custo ou dificuldade de remediação;
- inferência por LLM;
- composição automática com `direct_fit`;
- `transition_potential`.

O objetivo é manter requisitos práticos auditáveis sem alterar ou mascarar o `matching-v1.2` já validado.
