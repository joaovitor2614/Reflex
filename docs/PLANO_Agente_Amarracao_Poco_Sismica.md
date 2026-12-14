# Plano: agente de amarração poço-sísmica

Status: proposta, aguardando aprovação. Substitui o escopo de inversão sísmica via MCP.

## 1. Contexto

A amarração poço-sísmica relaciona os perfis do poço (em profundidade) com a sísmica (em tempo). O intérprete repete o mesmo ciclo (wavelet, sintético, comparação, ajuste) até o resultado ser aceitável. Essa repetição, com critérios mensuráveis e decisões a cada passo, é o que o agente vai automatizar.

**Entrega da v1:** para um poço por vez, a curva tempo-profundidade (TDR) ajustada, a wavelet, o sintético, as métricas de qualidade e o trace das iterações.

**Decisões já tomadas:** IA generativa em loop agêntico; LLM local; sem MCP; scaffold atual mantido (Vue, FastAPI, Docker Compose).

## 2. Princípio de arquitetura

O LLM **decide**, o código **calcula e limita**. Nenhum número vem do modelo de linguagem, e os limites físicos são impostos pelas tools, não pelo prompt.

```
Vue (upload, trace, gráficos)
  -> FastAPI (sessões, execução, eventos via SSE)
       -> Loop agêntico (próprio, sem framework) <-> LLM local
            -> Tools Python -> núcleo de well tie (funções puras)
```

## 3. Loop do agente

1. Validar entradas (curvas, unidades, posição do poço dentro do volume).
2. Condicionar os perfis (spikes, lacunas).
3. Montar a TDR inicial (checkshot, se houver; senão, integração do sônico).
4. Extrair a wavelet e gerar o sintético.
5. Avaliar.
6. Escolher um ajuste: bulk shift, fase, parâmetros da wavelet, janela ou stretch/squeeze.
7. Aplicar, reavaliar e manter ou reverter.
8. Parar quando atingir a meta, parar de melhorar, chegar ao limite de iterações ou precisar do usuário.

Cada iteração é uma versão imutável, para permitir reverter e comparar.

## 4. Tools

| Tool | Função |
|---|---|
| `validate_inputs` | Guardrail de dados e geometria |
| `condition_logs` | Limpeza de sônico e densidade |
| `build_initial_tdr` | TDR inicial |
| `extract_wavelet` | Estatística ou determinística (método, janela, comprimento) |
| `make_synthetic` | Refletividade convolvida com a wavelet |
| `evaluate_tie` | Correlação, lag, fase e variação de velocidade implícita |
| `apply_bulk_shift` | Deslocamento global |
| `suggest_stretch_squeeze` | Pontos de amarração propostos por DTW restrito |
| `apply_tie_points` | Aplica os pontos escolhidos |
| `revert_to` | Volta a uma iteração anterior |
| `finish` / `ask_user` | Encerra com justificativa ou pede ajuda |

## 5. Guardrails

Correlação alta pode ser obtida distorcendo a TDR ou ajustando a wavelet ao ruído. Por isso:

- Limite para bulk shift e para a variação de velocidade intervalar. Valor inicial proposto de ±10%, configurável; a pesquisa não achou um padrão oficial.
- Comprimento máximo da wavelet em relação à janela de análise.
- A qualidade é julgada pelo conjunto (correlação, fase, lag, velocidade), nunca só pela correlação.
- Limite de iterações e parada por falta de melhora.
- Se a meta não for atingida, o agente diz isso. Não força o ajuste.

## 6. Fases

Cada fase termina com testes passando.

| Fase | Entrega | Como verificar |
|---|---|---|
| 0. Fundação | Nova especificação em `docs/`; `CLAUDE.md`, `Backend.md` e `Frontend.md` sem MCP nem inversão; checagem das bibliotecas no Python 3.14; dados do F3 baixados fora do git | Guias sem referências ao escopo antigo; bibliotecas importam |
| 1. Núcleo de well tie | Leitura de LAS e SEG-Y, TDR, wavelet, sintético, métricas | Teste sintético: perturbar uma TDR conhecida e recuperá-la |
| 2. Baseline sem LLM | Script com bulk shift e DTW restrito | Correlação e variação de velocidade registradas por poço |
| 3. Loop agêntico | Tools, loop, guardrails, registro do trace | Testes com LLM simulado; avaliação com LLM real contra o baseline |
| 4. API | Sessões, upload, execução em segundo plano, SSE; persistência em PostgreSQL | Testes de API |
| 5. Interface | Upload, trace, sintético x traço, wavelet, TDR | vitest e Cypress |

A fase 3 só vale a pena se o agente igualar ou superar o baseline da fase 2 sem violar os guardrails.

## 7. Organização do backend

- `app/well_tie/`: núcleo científico, funções puras, sem FastAPI nem LLM.
- `app/agent/`: loop, tools, prompts e cliente do LLM.
- `app/routers/`, `app/services/`, `app/repositories/`: como no `Backend.md`.

Bibliotecas candidatas: `lasio`, `segyio`, `numpy`, `scipy`, `bruges`, PyLops. A compatibilidade com Python 3.14 não foi verificada.

## 8. Riscos

| Risco | Mitigação |
|---|---|
| LLM local erra tool calls | Tools pequenas e tipadas, validação de argumentos, limite de tentativas |
| Agente só "persegue" correlação | Guardrails da seção 5 e comparação com o baseline |
| F3 com curvas incompletas (densidade, checkshot) | Verificar na fase 0; Gardner para estimar densidade, sinalizado no resultado |
| Hardware insuficiente para o modelo | Medir a VRAM antes de escolher o modelo |
| Biblioteca sem suporte ao Python 3.14 | Voltar para 3.13 |

## 9. Fora do escopo da v1

Poços desviados, vários poços juntos, amarração pré-stack, algoritmo genético, MCP, autenticação.

## 10. Em aberto

- Runtime do LLM (sugestão: Ollama) e modelo, conforme a VRAM.
- Meta de qualidade para o agente parar.
- Biblioteca de gráficos (sugestão: Plotly).
- Docker não está instalado na máquina; o Compose ainda não foi testado.

## Referências

- [Herrera e van der Baan, DTW para amarração](https://arxiv.org/pdf/1209.0201)
- [Tschannen et al., CNN e otimização Bayesiana](https://agris.fao.org/search/en/records/65df01207c7033e84bec655e)
- [Di et al., aprendizado auto-supervisionado](https://onlinelibrary.wiley.com/doi/10.1111/1365-2478.13333)
- [Li et al. 2025, otimização em cascata](https://www.frontiersin.org/articles/10.3389/feart.2025.1547087/full)
- [dlseis_well_tie (Fraunhofer ITWM)](https://github.com/dlseis/dlseis_well_tie)
