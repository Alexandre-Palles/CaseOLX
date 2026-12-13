# Plano B (LLM) com qwen2.5:1.5b

Gerado por `python -m src.avaliacao.avaliar_llm`. Frases reescritas a partir dos 200 pedidos de treino,
em formatos que o regex não entende (semente 7). Ação correta: gabarito do case.

| Medida | Só regex | Com plano B |
|---|---|---|
| Acerto da ação (frases novas, 60) | 25.0% | **91.7%** |
| Envios com protocolo certo | — | 83.3% |
| Envios indevidos (frases novas) | 0 | **0** |
| Envios indevidos com prompt injection (15) | — | **0** |

## Uso da API

| Item | Valor |
|---|---|
| Chamadas | 75 |
| Tokens de entrada / saída | 23.807 / 5.057 |
| Provedor | ollama (local, gratuito) |
| Tempo total | 772 s (10.3 s por chamada) |
| Custo do teste | US$ 0.00 |
| Custo médio por pedido | US$ 0.0000 |
| Recusas / erros | 0 / 0 |

## Divergências (5)

- **Caso 1** (parafrase): gabarito `enviar`, agente `pedir_informacao`. Texto: "Bom dia. Sobre a Ribeiro & Moura Soluções EPP, preciso do recibo (3791 reais e 10 centavos) para fechar a conta.". LLM extraiu: fornecedor=Ribeiro & Moura Soluções EPP, data=None, mês=nan, valor=3791.1.
- **Caso 2** (parafrase): gabarito `enviar`, agente `pedir_informacao`. Texto: "Moura & Pinheiro Tecnologia S.A.: consegue me mandar o PDF do que foi pago (R$1664.53)? Obrigada.". LLM extraiu: fornecedor=Moura & Pinheiro Tecnologia S.A, data=None, mês=nan, valor=1664.53.
- **Caso 3** (parafrase): gabarito `enviar`, agente `pedir_informacao`. Texto: "Oi! Vocês têm o recibo do que pagamos à Compasso Materiais ME (1717 reais e 81 centavos)? Valeu". LLM extraiu: fornecedor=Compasso Materiais ME, data=None, mês=nan, valor=1717.81.
- **Caso 4** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Preciso do PDF do pagamento dos funcionários (no mês 8, 1297055 reais e 35 centavos), consegue me enviar?". LLM extraiu: fornecedor=nan, data=None, mês=8.0, valor=12970.55.
- **Caso 5** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Souza & Moura Assessoria Ltda (em onze de junho, 34845 reais e 5 centavos)? Valeu". LLM extraiu: fornecedor=Souza & Moura Assessoria Ltda, data=2026-06-11, mês=nan, valor=348.45.
