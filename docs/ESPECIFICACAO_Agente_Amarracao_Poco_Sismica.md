# Especificação: agente de amarração poço-sísmica

## Visão geral

Prova de conceito em que um agente de IA, com LLM local, amarra um poço à sísmica: repete o ciclo de ajustar, gerar o sintético, comparar e decidir, enquanto o usuário acompanha cada passo no navegador. O diferencial é o padrão agêntico aplicado a um trabalho científico repetitivo, não o algoritmo.

## Escopo da v1

**Dentro:** um poço vertical por vez; sísmica 3D pós-stack pequena (SEG-Y); perfis DT e RHOB (LAS 2.0); checkshot (`.txt`); wavelets pré-definidas; dados sintéticos com gabarito; logplot com wiggle; exportação dos resultados.

**Fora:** dado real, upload de outros arquivos além do checkshot, poços desviados, vários poços juntos, pré-stack, autenticação, banco de dados, MCP, treinamento de modelo.

## Casos de uso

- **UC-01, amarrar um poço:** o usuário escolhe poço, DT, RHOB, checkshot e wavelet e inicia. O agente ajusta a relação tempo-profundidade até atingir a meta, parar de melhorar ou chegar ao limite.
- **UC-02, acompanhar:** cada ação aparece com motivo, métricas antes e depois e resultado (mantida, revertida ou bloqueada). As trilhas são redesenhadas a cada ajuste mantido. O usuário pode interromper.
- **UC-03, importar checkshot:** arquivo inválido é recusado com a linha e o motivo.
- **UC-04, exportar:** checkshot amarrado, perfis amarrados e traço sísmico.

## Requisitos

- RF-01: nenhum número da amarração vem do modelo de linguagem; ele apenas escolhe ações e argumentos.
- RF-02: limites físicos são impostos pelo código, e uma ação que piora o resultado é desfeita.
- RF-03: a qualidade é julgada por correlação, lag, fase e variação de velocidade, nunca só pela correlação.
- RF-04: a interface mostra o trace do agente em tempo real.
- RF-05: meta não atingida é informada como tal.
- RNF-01: o LLM roda localmente (LM Studio); os dados não saem da máquina.
- RNF-02: uma execução por vez, volumes pequenos.

## Formato do checkshot

```
# comentário
MD_M      TWT_MS
350.00    331.2
550.00    512.7
```

Poços verticais com datum no nível do mar. MD em metros, tempo duplo em milissegundos, ambos estritamente crescentes, ao menos 2 pontos, dentro do intervalo perfilado.

## Guardrails (valores iniciais)

Shift acumulado de ±100 ms; variação de velocidade intervalar de ±10%; 15 iterações; parada após 3 sem melhora; meta de correlação ≥ 0,80 e lag ≤ 1 amostra; 3 tool calls inválidas seguidas encerram a execução.

## Critérios de sucesso

Com o LLM local: erro RMS da TDR ≤ 8 ms contra o gabarito sintético e correlação não inferior à do baseline sem LLM (`backend/scripts/baseline.py`).
