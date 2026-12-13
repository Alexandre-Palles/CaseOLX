# Estimativa de custo e impacto

> **Em resumo**
> - **Custo do exercício:** R$ 0 de API e a assinatura mensal do plano Pro do Claude (US$ 20, ≈ R$ 110), usada para desenvolver. A segunda leitura dos pedidos de risco e os testes usaram um **modelo local gratuito** (Ollama).
> - **Medido:** cerca de 500 tokens de entrada e 60 de saída por chamada do plano B, e 10 s por chamada no notebook.
> - Ligar a reescrita das respostas custaria de **US$ 0,40 a US$ 15** por ciclo de 8.000 pedidos, conforme o modelo.
> - **Impacto:** de cerca de **800 h** para cerca de **142 h** de trabalho manual por ciclo (**−82%**).

**Nesta página:** [1. Custo do exercício](#1-custo-do-exercício) · [2. Camada LLM](#2-camada-llm) · [3. Produção](#3-produção) · [4. Horas economizadas](#4-horas-economizadas)

**Premissas:** US$ 1 = R$ 5,50. Preços da API por milhão de tokens:

| Modelo | Entrada | Saída |
|---|---|---|
| Claude Opus 5.5 | US$ 4 | US$ 20 |
| Claude Sonnet 5.5 | US$ 2 | US$ 10 |
| Claude Haiku 5.5 | US$ 0,10 | US$ 0,50 |

---

## 1. Custo do exercício

| Item | Custo | Por quê |
|---|---|---|
| Preparação, regex e regras | R$ 0 | Rodam no computador, sem API |
| Segunda leitura dos 809 pedidos de risco | R$ 0 | Modelo local gratuito, cerca de 9 s por pedido |
| Plano B de extração, na base | R$ 0 | O regex entendeu os 8.000 pedidos |
| Plano B, no teste com frases novas | R$ 0 | Modelo local gratuito (Qwen 2.5 1,5B no Ollama), 300 chamadas em 4 rodadas |
| IA lendo os 200 pedidos do gabarito | R$ 0 | O mesmo modelo local, 400 chamadas em 2 execuções ([resultado](validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos)) |
| Reescrita das respostas | R$ 0 | Opcional; não foi executada |
| Claude Code (assistente) | US$ 20 por mês (≈ R$ 110) | Plano Pro, de valor fixo: não há cobrança por token. Preço de [tabela](https://claude.com/pricing) no plano mensal; pode variar por região e impostos. Usado para desenvolver; não entra no custo de rodar o agente |

---

## 2. Camada LLM

### O que foi executado

| Uso | Executado? | Como |
|---|---|---|
| Segunda leitura | **Sim**, nos 809 pedidos de risco | Modelo local gratuito ([resultado](validacao.md#6-segunda-leitura-pela-ia)) |
| Plano B de extração | **Sim**, em 300 frases que o regex não entende | Modelo local gratuito ([resultado](validacao.md#4-plano-b-com-llm)) |
| Reescrita das respostas | Não | Muda só o tom, não a decisão; o texto padrão já cumpre a política |

**Por que um modelo local e não o Claude:** para não gerar custo no exercício. A API do Claude é paga por token e não tem camada gratuita. A camada LLM é a mesma para os dois provedores; em produção, a recomendação é o Claude.

### Medido no teste do plano B

| Medida | Valor |
|---|---|
| Chamadas | 300 (4 rodadas de 75) |
| Tokens por chamada (versão final) | ≈ 500 de entrada e ≈ 60 de saída |
| Tempo por chamada | ≈ 10 s, num notebook i3 com 4 GB de RAM e sem placa de vídeo |
| Custo | R$ 0 |

Os tokens foram contados pelo modelo local. No Claude a contagem muda um pouco, e o Opus 5.5 também gasta tokens de raciocínio interno.

### Quanto custaria com o Claude

Com os tokens medidos, o plano B custaria por chamada:

| Modelo | Por chamada | 400 chamadas (5% de 8.000 pedidos) |
|---|---|---|
| Claude Haiku 5.5 | ≈ US$ 0,00008 | ≈ US$ 0,03 (≈ R$ 0,18) |
| Claude Opus 5.5 | ≈ US$ 0,003, sem contar o raciocínio | ≈ US$ 1 a 2 (≈ R$ 6 a 11) |

Para medir com o Claude, defina `ANTHROPIC_API_KEY` e rode `python -m src.avaliacao.avaliar_llm --modelo claude-haiku-5-5`.

### Estimativa da reescrita

Cerca de 350 tokens de entrada e 120 de saída por reescrita, só nos 3.999 envios:

| Modelo | Por ciclo de 8.000 pedidos |
|---|---|
| Claude Haiku 5.5 | ≈ US$ 0,40 (≈ R$ 2) |
| Claude Opus 5.5 | ≈ US$ 15 (≈ R$ 80) |

---

## 3. Produção

### Custo por ciclo de 8.000 pedidos

| Componente | Custo |
|---|---|
| Preparação, regras e textos padrão | ≈ R$ 0 (só infraestrutura) |
| Segunda leitura, nos pedidos de risco (809) | Haiku: ≈ R$ 0,36 · Opus: ≈ R$ 12 a 22 · modelo local: R$ 0 (≈ 2 h no notebook) |
| Segunda leitura, em todos os pedidos | Haiku: ≈ R$ 3,50 · Opus: ≈ R$ 110 a 220 · modelo local: R$ 0 (mais de 20 h) |
| Plano B, supondo 5% de frases novas | Haiku: ≈ R$ 0,18 · Opus: ≈ R$ 6 a 11 · modelo local: R$ 0 (≈ 70 min no notebook) |
| Reescrita (opcional) | Ver seção 2 |

São estimativas com os tokens medidos no modelo local. O raciocínio interno do Claude pode aumentar o valor.

### Como reduzir o custo

1. **Reescrever só os envios** (já implementado). "Pedir" e "escalar" usam o texto padrão. Corta cerca de metade das chamadas.
2. **Usar um modelo menor.** O Haiku custa cerca de 40 vezes menos que o Opus e basta para tarefas simples. Medir a qualidade numa amostra antes de trocar.
3. **Cache do prompt** de instruções, que é sempre igual.
4. **Processamento em lote** (Batch API, 50% de desconto) quando não há pressa.
5. **Esforço baixo** de raciocínio (já configurado).

---

## 4. Horas economizadas

**Medido na base:** os 8.000 pedidos são todos de novembro de 2026, em 20 dias úteis. São **400 por dia útil**, em média (de 370 a 443). Por isso, um ciclo equivale a um mês.

**Premissa:** hoje cada pedido leva cerca de **6 minutos** (ler, procurar o comprovante, checar a permissão e responder). O enunciado não informa esse tempo.

| Cenário | Pedidos | Tempo por pedido | Horas |
|---|---|---|---|
| **Hoje, tudo manual** | 8.000 | 6 min | **800 h** |
| Agente: enviar e pedir | 5.999 | automático | ≈ 0 h |
| Agente: escalados (com tudo preenchido) | 2.001 | ~4 min | ≈ 133 h |
| Agente: revisão dos envios de risco | 509 | ~1 min | ≈ 8,5 h |
| **Total com o agente** | | | **≈ 142 h (−82%)** |

**Atenção:** os tempos são premissas, a validar com o time financeiro. A economia passa de 60% mesmo em dois cenários piores: se hoje cada pedido levar só 3 minutos (64%), ou se cada escalado levar o dobro, 8 minutos (65%).

---

[← Validação](validacao.md) · [Guia de leitura](../GUIA_DE_LEITURA.md) · Próximo: [Registro do uso de IA →](registro_uso_ia.md)
