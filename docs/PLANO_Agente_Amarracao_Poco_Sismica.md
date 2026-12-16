# Plano: agente de amarração poço-sísmica (v1 em uma entrega)

Status: implementado. Agente real (`qwen/qwen3.5-9b`, 2026-12-15): TDR RMS de 4,1 a 5,4 ms nos três poços (meta atendida); correlação abaixo do baseline no WELL-01 (0,803 x 0,819) e no WELL-02 (0,777 x 0,812), igual no WELL-03.

## 1. Objetivo

Um harness agêntico, com LLM local, que amarra um poço à sísmica enquanto o usuário acompanha os ajustes e as métricas em tempo real no navegador.

**Entradas escolhidas na tela:** poço, perfil DT (sônico), perfil RHOB (densidade), checkshot (arquivo `.txt`) e wavelet.

**Saídas:** checkshot amarrado, perfis amarrados e traço sísmico exportável.

**Entrega única:** as etapas da seção 9 são executadas em sequência, sem pausas para aprovação. Cada uma só termina com seus testes passando.

## 2. Decisões

| Tema | Decisão |
|---|---|
| Agente | LangChain + LangGraph, a família com mais downloads em Python; o LangGraph dá o controle do loop |
| LLM | Qwen no LM Studio, API compatível com OpenAI em `http://localhost:1234/v1` (`ChatOpenAI`) |
| Dados | Sintéticos com gabarito. Dado real (F3) fica para depois |
| Tempo real | Server-Sent Events do FastAPI para o Vue |
| Logplot | [`wellioviz`](https://github.com/JustinGOSSES/wellioviz) (Apache-2.0, baseado em D3), com o visual do `DESIGN.md` |
| Persistência | Arquivos em `backend/data/` (fora do git). PostgreSQL fica para depois |
| MCP | Fora |

"Agente interagindo com a interface" significa que a tela reflete cada ação dele ao vivo. Ele não controla o navegador.

## 3. Dados sintéticos

`backend/scripts/make_synthetic.py`, com semente fixa:

- Modelo de camadas com variação lateral, amostrado mais fino que a sísmica.
- Volume 3D pequeno em SEG-Y.
- 3 poços verticais em LAS 2.0, com `DT` e `RHOB` e uma variante degradada de cada (ruído, washout), para a escolha na tela fazer diferença.
- Wavelets: Ricker 25 Hz, Ricker 35 Hz, Ormsby e uma com fase rotacionada.
- TDR verdadeira (gabarito).
- Um checkshot `.txt` por poço: poucos pontos, com ruído e deslocamento em relação ao gabarito.
- Drift no sônico em relação ao modelo verdadeiro.

O gabarito fica em arquivo separado, que o agente e a API não leem. Ruído na sísmica e amostragem diferente evitam que o problema seja fácil demais por usar o mesmo modelo direto dos dois lados.

### Formato do checkshot (`.txt`)

```
# well: WELL-01
# datum: MSL
MD_M      TWT_MS
250.0     212.4
500.0     438.9
```

Colunas separadas por espaço ou tabulação; linhas com `#` são comentários. A importação rejeita, dizendo a linha e o motivo: cabeçalho ou unidade ausente, menos de 2 pontos, MD ou TWT que não crescem e pontos fora do intervalo do poço.

## 4. Núcleo científico (`app/well_tie/`)

Funções puras, sem FastAPI nem LLM:

1. Ler LAS, SEG-Y e checkshot `.txt`, convertendo unidades pelo cabeçalho.
2. TDR inicial: interpolação do checkshot, com o sônico integrado e calibrado entre os pontos (correção de drift).
3. Impedância `AI = RHOB × Vp`, refletividade em tempo, convolução com a wavelet.
4. Métricas: correlação na janela, lag, fase residual, erro normalizado e variação máxima de velocidade intervalar.
5. Ajustes: bulk shift, stretch/squeeze por pontos de amarração, rotação de fase.
6. Sugestões: shift por correlação cruzada e pontos por DTW restrito.

## 5. Harness (`app/agent/`)

```
preparar (determinístico) -> LLM escolhe uma ação -> executar tool
   -> juiz (determinístico): manter, reverter ou bloquear -> LLM ... -> fim
```

O LLM **propõe**; o código **calcula, julga e limita**.

| Tool | Argumentos (todas pedem também `reason`) |
|---|---|
| `suggest_bulk_shift` | - |
| `apply_bulk_shift` | `shift_ms` |
| `suggest_tie_points` | `max_points` |
| `apply_tie_point` | `time_ms`, `shift_ms` |
| `rotate_phase` | `degrees` |
| `finish` | `summary` |

- `reason` alimenta o trace, sem depender de o modelo expor raciocínio.
- O agente não troca a wavelet escolhida pelo usuário. Pode sugerir a troca no resumo.
- Cada iteração é imutável. A melhor versão é sempre a entregue.

**Guardrails (valores iniciais propostos, configuráveis):**

| Regra | Valor |
|---|---|
| Bulk shift acumulado | ±100 ms |
| Variação de velocidade intervalar | ±10% |
| Máximo de iterações | 15 |
| Parada sem melhora | 3 iterações |
| Meta | correlação ≥ 0,80 e lag ≤ 1 amostra |
| Falhas seguidas de tool call | 3, depois encerra com erro |

Meta não atingida é um resultado válido e informado como tal.

**LLM:** `LLM_BASE_URL` e `LLM_MODEL` no `.env` (modelo vazio: usa o carregado, via `/v1/models`). No Docker, a URL é `http://host.docker.internal:1234/v1`.

## 6. API

| Rota | Função |
|---|---|
| `GET /wells`, `GET /wells/{id}` | Poços e curvas disponíveis |
| `GET /wavelets` | Wavelets |
| `POST /wells/{id}/checkshots` | Importa um checkshot `.txt` |
| `GET /wells/{id}/checkshots` | Checkshots do poço |
| `GET /llm/status` | LM Studio acessível e modelo carregado |
| `POST /runs` | `well_id`, `dt_curve`, `rhob_curve`, `checkshot_id`, `wavelet_id` |
| `GET /runs/{id}/events` | SSE: ação, métricas, curvas, decisão do juiz, fim, erro |
| `POST /runs/{id}/stop` | Interrompe |
| `GET /runs/{id}/exports/{arquivo}` | Downloads |

Uma execução por vez.

**Arquivos exportados:**

- `checkshot_tied.txt`: mesmo formato da importação, para poder ser reimportado.
- `logs_tied.las`: DT e RHOB originais, `DT_TIED`, AI e TWT.
- `seismic_trace.csv` e `.sgy`: traço na posição do poço (o CSV inclui o sintético).

## 7. Interface (Vue)

Uma tela:

- **Topo:** poço, DT, RHOB, checkshot (com botão de importar `.txt`), wavelet, botões "Run tie" e "Stop", estado do LM Studio.
- **Centro:** logplot com eixo de tempo (TWT) comum: DT, RHOB, AI, sísmica, sintético e TDR, redesenhado a cada iteração, com antes e depois.
- **Direita:** passos do agente (ação, motivo, métricas, mantido, revertido ou bloqueado).
- **Rodapé:** correlação, lag, fase, variação de velocidade e downloads.

### Track de sísmica (wiggle)

Segue a imagem de referência enviada:

- 5 traços lado a lado, com o mesmo eixo de tempo das outras trilhas.
- Linha fina, lóbulos positivos preenchidos em preto e negativos sem preenchimento.
- Fundo cinza claro (`--color-surface-sunken`) e linhas horizontais de tempo.
- Os 5 traços repetem o traço na posição do poço, como é usual em telas de amarração.

O sintético usa o mesmo desenho em vermelho, sem preenchimento.

**Como fazer com o `wellioviz`:** ele não tem função de wiggle, mas preenche a área entre duas curvas. Para cada traço: a amplitude deslocada na horizontal, mais o preenchimento entre `max(amplitude, 0)` e a linha de base. O eixo vertical dele é linear; recebe TWT no lugar de profundidade.

**Plano B:** se o teste da etapa 2 falhar (wiggle, eixo em TWT ou build no Vite), o track de sísmica é desenhado em D3, alinhado às trilhas do `wellioviz`, e isso é informado.

As cores vêm dos tokens, lidas em tempo de execução. O pacote não tem tipos, então entra uma declaração em `src/typings/`.

Erros dizem o que fazer (ex.: "Start the LM Studio server and load a model").

## 8. Verificação

| Nível | O que prova |
|---|---|
| Núcleo | Com wavelet correta e TDR verdadeira, a correlação é alta; um shift conhecido é recuperado |
| Checkshot | Arquivo válido é lido; cada caso inválido é rejeitado; exportar e reimportar dá a mesma TDR |
| Guardrails | Ação fora do limite é bloqueada e não altera o estado |
| Harness | Loop completo com LLM falso: manter, reverter, parar |
| Baseline | Script sem LLM (shift + DTW) registra métricas por poço |
| Agente real | Com o LM Studio: erro RMS da TDR ≤ 8 ms contra o gabarito e correlação não inferior à do baseline |
| API | Eventos SSE em ordem; exports reabrem com `lasio` e `segyio` |
| Interface | vitest para store e componentes; Cypress com SSE simulado |
| Ponta a ponta | Uma amarração no navegador, com captura de tela |

Os limites do agente real serão calibrados com o baseline. Se o agente não o igualar, isso é relatado, sem afrouxar o critério.

## 9. Ordem de execução

1. Reescrever a especificação em `docs/`, o `CLAUDE.md`, o `Backend.md` e o `Frontend.md` para o novo escopo; remover a especificação antiga (fica no git).
2. **Testes de viabilidade:**
   - LM Studio: uma chamada de tool real, com e sem streaming. Se falhar, parar e avisar.
   - `wellioviz`: track de wiggle com eixo em TWT, no build do Vite. Se falhar, usar o plano B.
3. Gerador sintético.
4. Núcleo e baseline.
5. Harness.
6. API e exports.
7. Interface.
8. Compose, ponta a ponta e `README.md`.

## 10. Riscos

| Risco | Mitigação |
|---|---|
| Modelo local erra tool calls | Poucas tools, argumentos simples, validação, limite de falhas |
| Contexto do LLM estoura | Enviar métricas resumidas, nunca as curvas |
| `wellioviz` antigo (última versão no npm em 06/2024, D3 v5, sem tipos, dependências estranhas como `npm`) | Isolar em um único componente, rodar `npm audit` e relatar; plano B em D3 |
| Correlação inflada | Juiz determinístico, limites e comparação com o gabarito |
| SSE retido pelo proxy do Vite | Testar na etapa 6 |
| Container não alcança o LM Studio | Testar `host.docker.internal`; alternativa: backend fora do Docker |
| GPU AMD (RX 9060 XT, 16 GB) | A inferência fica no LM Studio; o backend não usa GPU |

## 11. Fora do escopo

Dado real, upload de outros arquivos além do checkshot, poços desviados, vários poços juntos, pré-stack, autenticação, PostgreSQL, MCP.

## 12. Antes de executar

- Iniciar o servidor do LM Studio e carregar o modelo Qwen, com contexto de pelo menos 8k tokens. Em 15/12/2026, `localhost:1234` não respondeu.
- Docker não está instalado. Sem ele, a etapa do Compose não pode ser verificada.
