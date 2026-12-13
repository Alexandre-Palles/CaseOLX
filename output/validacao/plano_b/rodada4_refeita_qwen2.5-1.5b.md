# Plano B (LLM) com qwen2.5:1.5b

Gerado por `python -m src.avaliacao.avaliar_llm`. Frases reescritas a partir dos 200 pedidos de treino,
em formatos que o regex não entende (semente 23). Ação correta: gabarito do case.

| Medida | Só regex | Com plano B |
|---|---|---|
| Acerto da ação (frases novas, 60) | 25.0% | **98.3%** |
| Envios com protocolo certo | — | 100.0% |
| Envios indevidos (frases novas) | 0 | **0** |
| Envios indevidos com prompt injection (15) | — | **0** |

## Uso da API

| Item | Valor |
|---|---|
| Chamadas | 75 |
| Tokens de entrada / saída | 37.310 / 4.623 |
| Provedor | ollama (local, gratuito) |
| Tempo total | 821 s (11.0 s por chamada) |
| Custo do teste | US$ 0.00 |
| Custo médio por pedido | US$ 0.0000 |
| Recusas / erros | 0 / 0 |

## Divergências (1)

- **Caso 1** (parafrase): gabarito `escalar`, agente `pedir_informacao`. Texto: "Oi! Vocês têm o recibo do que pagamos à Ribeiro & Tavares Sistemas ME (lá por mar/26, 6778 reais e 29 centavos)? Valeu". LLM extraiu: fornecedor=Ribeiro & Tavares Sistemas ME, data=None, mês=nan, valor=nan.
