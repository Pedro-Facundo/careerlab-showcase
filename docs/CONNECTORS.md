# Conectores de oportunidades

## Princípio

Um conector existe apenas para trazer dados para o formato canônico `JobOpportunity`.

Ele não decide score, não modifica o perfil, não registra decisão humana e não envia candidatura.

## Contrato

O contrato mínimo está em `careerlab.sources.base.JobSource`:

```python
class JobSource(Protocol):
    name: str

    def collect(self) -> Iterable[JobOpportunity]: ...
```

## Ordem de preferência para novas fontes

1. API oficial ou feed documentado;
2. e-mails e alertas recebidos legitimamente pelo usuário;
3. páginas públicas com coleta permitida e baixo risco operacional;
4. importação manual de URL, texto ou JSON;
5. automação de navegador somente após análise específica de necessidade, estabilidade e regras da fonte.

## Requisitos de um conector

Antes de habilitar uma fonte em execução contínua, documentar:

- nome e finalidade;
- método de acesso;
- campos disponíveis;
- política de autenticação;
- frequência máxima de coleta;
- forma de paginação ou cursor;
- tratamento de rate limit;
- estratégia de retry;
- deduplicação;
- riscos de termos de uso;
- dados sensíveis envolvidos;
- mecanismo de desligamento.

## Proibições no núcleo

- armazenar senha em código ou fixture;
- salvar cookie de sessão no Git;
- contornar CAPTCHA;
- burlar rate limit;
- esconder automação de uma plataforma;
- misturar coleta e candidatura no mesmo adaptador;
- transformar falha de um conector em falha do CareerLab inteiro.

## Fonte atual

`ManualJSONSource` é a fonte de referência da fundação. Ela permite validar pipeline, storage, deduplicação e matching sem rede.

## Próximas fontes candidatas

Antes da implementação será feita uma avaliação separada das fontes que melhor cobrem os cargos e segmentos de interesse. O objetivo não é maximizar quantidade de portais, mas cobertura útil e sustentável.
