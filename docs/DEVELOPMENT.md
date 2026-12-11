# Desenvolvimento local

## Requisitos

- Python 3.11 ou 3.12;
- Git;
- nenhuma conta externa é necessária para o núcleo atual.

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e .[dev]
```

No Windows PowerShell, a ativação normalmente é:

```powershell
.venv\Scripts\Activate.ps1
```

## Testes

```bash
pytest -q
```

O CI também executa compilação do pacote e smoke da CLI em Python 3.11 e 3.12.

## Primeiro fluxo manual

Inicialize o banco:

```bash
careerlab init-db
```

Copie o perfil sintético para uma área privada antes de personalizá-lo:

```bash
mkdir -p data/private
cp data/examples/profile.example.json data/private/profile.json
```

`data/private/` é ignorado pelo Git.

Versione o perfil no banco local:

```bash
careerlab import-profile --file data/private/profile.json
```

Importe a vaga de exemplo:

```bash
careerlab import-job --file data/examples/job.example.json
```

O comando imprime o fingerprint da oportunidade. Use esse valor para calcular e persistir o matching:

```bash
careerlab score --fingerprint <FINGERPRINT>
```

Para listar oportunidades:

```bash
careerlab list
```

Para registrar uma decisão humana:

```bash
careerlab decide --fingerprint <FINGERPRINT> --status review --reason "Quero avaliar depois"
```

## Dados privados

Nunca versionar no repositório:

- currículo real;
- telefone, endereço ou documentos pessoais;
- cookies e sessões de portais;
- tokens e chaves;
- banco SQLite operacional;
- materiais de candidatura contendo dados reais.

Use `data/private/`, `data/runtime/` ou outra área fora do Git para esses dados.

## Convenções

- domínio não depende de APIs externas;
- conectores retornam `JobOpportunity`;
- persistência é acessada pelo contrato `CareerRepository`;
- todo novo algoritmo de matching recebe uma versão própria;
- score sem explicação não entra no núcleo;
- ações externas permanecem separadas da análise;
- mudanças estruturais relevantes devem ganhar ADR em `docs/adr/`.
