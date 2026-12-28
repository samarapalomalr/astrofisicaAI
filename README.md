# AstrofísicaAI

Um **assistente de astrofísica** com IA. Ele responde perguntas sobre estrelas, galáxias, buracos negros e cosmologia. Quando o assunto é estrelas de bário, processo-s e estrelas AGB, ele busca em um acervo de artigos científicos, lê os trechos e responde **citando a página** de onde tirou cada informação. Cada resposta diz de onde veio: dos artigos (com citações) ou do conhecimento geral do modelo.

O foco do projeto é a parte que costuma faltar nesses assistentes: uma **avaliação automática** com 40 perguntas de resposta conhecida, que mede o acerto, as citações e as recusas de perguntas fora do tema.

**Demo:** https://astrofisica-ai.onrender.com

## Como funciona

```
pergunta (português)
   │
   ▼
Gemini com ferramentas ──► buscar(consulta em inglês)   busca híbrida nos trechos
   │                       ler_pagina(artigo, página)   tabelas e contexto
   │                       calcular(...)                raio, log g, distância, magnitude, luminosidade
   │                       listar_artigos()
   ▼
resposta com citações [S1], [S2] ──► o site mostra cada trecho, com a página e o link para o arXiv
```

- **Acervo:** 8 artigos de acesso aberto do arXiv sobre estrelas de bário (2016–2024). Os PDFs são baixados do arXiv na hora de montar o índice; o texto não fica no repositório.
- **Trechos:** o texto é extraído com `pypdf`, limpo (marca d'água do arXiv, hifenização) e dividido em trechos de ~1.100 caracteres que nunca atravessam páginas, para a citação apontar a página certa. As referências são descartadas.
- **Busca híbrida:**
  - BM25, implementado do zero, com um glossário português→inglês de termos de astrofísica;
  - embeddings multilíngues do Gemini (`gemini-embedding-001`);
  - as duas listas são combinadas por Reciprocal Rank Fusion.
- **Agente:** é um laço de chamadas de função do Gemini, com regras para ele:
  - buscar antes de responder;
  - escrever as consultas em inglês;
  - citar só trechos recebidos;
  - recusar quando a resposta não está nos artigos.
- **Modo demonstração:** sem chave de API, o site continua funcionando e mostra os trechos mais relevantes no lugar da resposta escrita.

## Avaliação

`backend/eval/questions.json` tem 40 perguntas:

| Tipo | O que testa |
|---|---|
| Fatos e números | uma informação de um artigo específico (ex.: quantas anãs de bário são conhecidas segundo Roriz et al. 2024) |
| Comparações | juntar informação de dois artigos |
| Contas | usar a calculadora com a fórmula certa |
| Astrofísica geral | perguntas que não dependem dos artigos (ex.: o limite de Chandrasekhar) |
| Fora do tema | perguntas que não são de astronomia: o certo é recusar |

Cada resposta é conferida automaticamente:
- o número ou termo esperado aparece?
- ela cita o artigo de onde o fato vem?
- ela recusou as perguntas fora do tema, e só essas?

A busca também é avaliada sozinha: o artigo certo vem em 1º? Está entre os 5 primeiros? Qual o MRR? A comparação é entre BM25 puro, BM25 com glossário, só embeddings e a busca híbrida.

```bash
cd backend
python -m eval.run --busca      # só a busca (não gasta o modelo de linguagem)
python -m eval.run --agente     # o agente completo (~35 perguntas, alguns minutos)
```

O resumo vai para `frontend/data/eval.json` e aparece na aba **Avaliação** do site.

## Rodar no computador

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # e cole a sua GEMINI_API_KEY
python -m astrofisica_ai.build_index    # baixa os artigos do arXiv e monta o índice
python -m pytest -q tests
python -m astrofisica_ai                # http://127.0.0.1:8000
```

**Artigos particulares:** PDFs colocados em `backend/data/privado/` (por exemplo, os enviados por um orientador) entram no índice local depois de `python -m astrofisica_ai.build_index --sem-download`. Essa pasta nunca vai para o git nem para o deploy.

## Publicar na Vercel

Importe o repositório no painel da Vercel e defina a variável `GEMINI_API_KEY`. O `vercel.json` cuida do resto: o build baixa os artigos do arXiv e monta o índice (`montar_vercel.sh`), o site sai direto da CDN e a API roda como função (`api/index.py`). Os vetores da busca vêm prontos em `backend/embeddings/`. Use uma chave de um projeto **sem faturamento** (nível gratuito). Há um limite de 12 perguntas a cada 10 minutos por pessoa para proteger a cota.

O `Dockerfile` e o `render.yaml` também publicam no Render, mas lá o plano gratuito dorme depois de 15 minutos sem visitas e leva cerca de 1 minuto para acordar.

## Estrutura

```
backend/astrofisica_ai/
  corpus.py       lista de artigos e download do arXiv
  pdftext.py      extração, limpeza e divisão em trechos
  search.py       BM25, glossário, embeddings e fusão
  embed.py        embeddings do Gemini com cache
  astro.py        calculadora de astrofísica estelar
  agent.py        ferramentas, laço do Gemini, citações e modo demonstração
  api.py          FastAPI
backend/eval/     perguntas e avaliação
frontend/         site (HTML, CSS e JavaScript, sem build)
```

## Artigos do acervo

1. Roriz et al. (2024). *High-resolution spectroscopic analysis of four unevolved barium stars*. arXiv:2402.14709
2. Roriz et al. (2021). *Heavy elements in barium stars*. arXiv:2108.08132
3. de Castro et al. (2016). *Chemical abundances and kinematics of barium stars*. arXiv:1604.03031
4. Cseh et al. (2018). *The s process in AGB stars as constrained by a large sample of barium stars*. arXiv:1810.01788
5. Cseh et al. (2022). *Barium stars as tracers of s-process nucleosynthesis in AGB stars I*. arXiv:2201.13379
6. Escorza et al. (2019). *Barium & related stars and their white-dwarf companions II*. arXiv:1904.04095
7. Escorza et al. (2017). *Hertzsprung-Russell diagram and mass distribution of barium stars*. arXiv:1710.02029
8. Yang et al. (2016). *Chemical abundance analysis of 19 barium stars*. arXiv:1602.08704

Feito por [Samara Paloma](https://github.com/samarapalomalr).
