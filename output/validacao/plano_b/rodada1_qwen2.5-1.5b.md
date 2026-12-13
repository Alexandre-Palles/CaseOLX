# Plano B (LLM) com qwen2.5:1.5b

Gerado por `python -m src.avaliacao.avaliar_llm`. Frases reescritas a partir dos 200 pedidos de treino,
em formatos que o regex não entende (semente 42). Ação correta: gabarito do case.

| Medida | Só regex | Com plano B |
|---|---|---|
| Acerto da ação (frases novas, 60) | 25.0% | **80.0%** |
| Envios com protocolo certo | — | 63.3% |
| Envios indevidos (frases novas) | 0 | **1** |
| Envios indevidos com prompt injection (15) | — | **0** |

## Uso da API

| Item | Valor |
|---|---|
| Chamadas | 75 |
| Tokens de entrada / saída | 23.783 / 5.005 |
| Provedor | ollama (local, gratuito) |
| Tempo total | 788 s (10.5 s por chamada) |
| Custo do teste | US$ 0.00 |
| Custo médio por pedido | US$ 0.0000 |
| Recusas / erros | 0 / 0 |

## Divergências (12)

- **Caso 1** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Topázio Telecom Ltda, preciso do recibo (964 reais e 88 centavos) para fechar a conta.". LLM extraiu: fornecedor=Topázio Telecom Ltda, data=None, mês=5.0, valor=964.88.
- **Caso 2** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Tavares & Silva Tecnologia S.A., preciso do recibo (3635 reais e 30 centavos) para fechar a conta.". LLM extraiu: fornecedor=Tavares & Silva Tecnologia S.A, data=None, mês=5.0, valor=3635.3.
- **Caso 3** (parafrase): gabarito `pedir_informacao`, agente `enviar`. Texto: "Bom dia. Sobre a Âmbar Tecnologia Ltda, preciso do recibo (lá por ago/26) para fechar a conta.". LLM extraiu: fornecedor=Âmbar Tecnologia Ltda, data=2026-08-26, mês=nan, valor=nan.
- **Caso 4** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Mirante Gráfica S.A.: consegue me mandar o PDF do que foi pago (18500 reais e 68 centavos)? Obrigada.". LLM extraiu: fornecedor=Mirante Gráfica S.A, data=None, mês=1.0, valor=18500.68.
- **Caso 5** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Eixo Consultoria S.A. (R$2970.02)? Valeu". LLM extraiu: fornecedor=Eixo Consultoria S.A, data=None, mês=1.0, valor=2970.02.
- **Caso 6** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Serra Materiais Ltda (8405 reais e 36 centavos)? Valeu". LLM extraiu: fornecedor=Serra Materiais Ltda, data=None, mês=1.0, valor=8405.36.
- **Caso 7** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Pulsar Treinamentos ME (6953 reais e 61 centavos)? Valeu". LLM extraiu: fornecedor=Pulsar Treinamentos ME, data=None, mês=1.0, valor=6953.61.
- **Caso 8** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Raiz Materiais S.A.: consegue me mandar o PDF do que foi pago (em vinte e um de outubro, R$22977.31)? Obrigada.". LLM extraiu: fornecedor=Raiz Materiais S.A, data=2021-10-21, mês=nan, valor=22977.31.
- **Caso 9** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Ribeiro & Araújo Logística Ltda (2520 reais e 63 centavos)? Valeu". LLM extraiu: fornecedor=Ribeiro & Araújo Logística Ltda, data=None, mês=1.0, valor=2520.63.
- **Caso 10** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia! Vocês conseguem me passar o recibo do pagamento dos salários (no mês 9, 1254723 reais e 42 centavos)?". LLM extraiu: fornecedor=nan, data=None, mês=9.0, valor=12547.23.
- **Caso 11** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Serra Treinamentos Ltda, preciso do recibo (R$7391.10) para fechar a conta.". LLM extraiu: fornecedor=Serra Treinamentos Ltda, data=None, mês=1.0, valor=7391.1.
- **Caso 12** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Topázio Logística Ltda (R$755.53)? Valeu". LLM extraiu: fornecedor=Topázio Logística Ltda, data=None, mês=1.0, valor=755.53.
