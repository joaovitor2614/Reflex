![Reflex - an AI agent that ties wells to seismic data](frontend/src/assets/logo/reflex-a-tied-head-banner.svg)

Agente de IA, com LLM local, que amarra um poço à sísmica e mostra cada passo no navegador.

## Como rodar

1. No LM Studio, carregue um modelo Qwen com suporte a tools (contexto de 8k ou mais) e inicie o servidor na porta 1234.
2. Na raiz do projeto: `docker compose up --build`
3. Abra http://localhost:5173

O conjunto de dados sintético (3 poços e um volume 3D) é criado na primeira execução, em `backend/data/`.

## Sem Docker

```
cd backend && uv sync && uv run python -m scripts.make_synthetic && uv run uvicorn app.main:app
cd frontend && npm install && npm run dev
```

## Uso

Escolha poço, DT, RHOB, checkshot e wavelet e clique em **Run tie**. Ao final, baixe o checkshot amarrado, os perfis (LAS) e o traço (CSV ou SEG-Y).

Formato do checkshot importado (`.txt`):

```
MD_M      TWT_MS
350.00    331.2
550.00    512.7
```

Especificação em [docs/](docs/ESPECIFICACAO_Agente_Amarracao_Poco_Sismica.md).
