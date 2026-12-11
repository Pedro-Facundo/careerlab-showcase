# Feedback e interação

Obrigado pelo interesse. Este repositório é um **recorte público para avaliação**, não um projeto de código aberto — por isso o foco aqui é **feedback**, não contribuição de código.

## O que é muito bem-vindo

- **Sugestões** sobre arquitetura, modelagem de domínio ou organização do projeto.
- **Dúvidas** sobre qualquer decisão de design (matching explicável, versionamento de algoritmo, separação perfil factual × conteúdo gerado).
- **Relatos** de erro ao rodar os testes ou a CLI.
- **Discussão** sobre o problema de inteligência de carreira em si.

Abra uma [Issue](../../issues) ou participe das [Discussions](../../discussions).

## Pull requests

Como o código é proprietário (veja [`LICENSE`](LICENSE)), eu geralmente **não** faço merge de PRs de código. Se você tem uma ideia de melhoria, prefira descrevê-la numa Issue — assim conversamos sobre ela sem questões de licenciamento.

## Rodando localmente

```bash
python -m venv .venv
. .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
```

Se algo não rodar na sua máquina, abra uma Issue com o sistema operacional, a versão do Python e a saída completa do erro.
