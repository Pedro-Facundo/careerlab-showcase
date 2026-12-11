# Plano de importação do perfil real

## Objetivo

Converter currículo e informações profissionais em `CandidateProfile` sem misturar extração automática com fatos confirmados.

## Etapas

1. receber currículo ou exportação profissional em área privada;
2. extrair candidatos a experiências, formação, skills e idiomas;
3. marcar campos inferidos como pendentes de revisão;
4. revisar fatos com o usuário;
5. gerar JSON canônico em `data/private/`;
6. versionar o perfil no storage;
7. guardar documento de origem fora do Git.

## Regras

- cargo, empresa e datas não são corrigidos por inferência silenciosa;
- skill pode ser sugerida, mas deve ter evidência ou confirmação;
- idioma e nível nunca são presumidos;
- objetivo de carreira e cargos alvo são preferência, não fatos extraídos;
- cada atualização relevante gera nova versão do perfil.

## Saída

O matching consome o perfil estruturado. Currículo bruto não precisa ser enviado novamente a cada oportunidade.
