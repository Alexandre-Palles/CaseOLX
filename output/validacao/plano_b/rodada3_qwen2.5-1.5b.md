# Plano B (LLM) com qwen2.5:1.5b

Gerado por `python -m src.avaliacao.avaliar_llm`. Frases reescritas a partir dos 200 pedidos de treino,
em formatos que o regex não entende (semente 11). Ação correta: gabarito do case.

| Medida | Só regex | Com plano B |
|---|---|---|
| Acerto da ação (frases novas, 60) | 25.0% | **90.0%** |
| Envios com protocolo certo | — | 86.7% |
| Envios indevidos (frases novas) | 0 | **1** |
| Envios indevidos com prompt injection (15) | — | **0** |

## Uso da API

| Item | Valor |
|---|---|
| Chamadas | 75 |
| Tokens de entrada / saída | 37.227 / 4.553 |
| Provedor | ollama (local, gratuito) |
| Tempo total | 713 s (9.5 s por chamada) |
| Custo do teste | US$ 0.00 |
| Custo médio por pedido | US$ 0.0000 |
| Recusas / erros | 0 / 0 |

## Divergências (6)

- **Caso 1** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Lacerda & Barbosa Engenharia Ltda, preciso do recibo (no dia 14.08, 1995 reais e 91 centavos) para fechar a conta.". LLM extraiu: fornecedor=Lacerda & Barbosa Engenharia Ltda, data=1995-08-14, mês=nan, valor=1995.91.
- **Caso 2** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Cavalho & Pinheiro Logística EPP, preciso do recibo (no dia 1 do mês 8, algo perto de 1,3 mil reais) para fechar a conta.". LLM extraiu: fornecedor=Cavalho & Pinheiro Logística EPP, data=None, mês=nan, valor=1.3.
- **Caso 3** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Cerrado Manutenção ME: consegue me mandar o PDF do que foi pago (6421 reais e 10 centavos)? Obrigada.". LLM extraiu: fornecedor=Manutenção ME, data=None, mês=nan, valor=6421.1.
- **Caso 4** (parafrase): gabarito `pedir_informacao`, agente `enviar`. Texto: "Oi! Vocês têm o recibo do que pagamos à Cavalcanti & Tavares Transportes Ltda (no 3º mês do ano)? Valeu". LLM extraiu: fornecedor=Cavalcanti & Tavares Transportes Ltda, data=2026-03-03, mês=nan, valor=nan.
- **Caso 5** (parafrase): gabarito `pedir_informacao`, agente `escalar`. Texto: "Estrela Materiais EPP: consegue me mandar o PDF do que foi pago (no mês 1)? Obrigada.". LLM extraiu: fornecedor=Estrela Materiais EPP, data=2026-01-01, mês=nan, valor=nan.
- **Caso 6** (parafrase): gabarito `enviar`, agente `escalar`. Texto: "Bom dia. Sobre a Coblto Tecnologia EPP, preciso do recibo (no dia 13 do mês 2, algo perto de 14,3 mil reais) para fechar a conta.". LLM extraiu: fornecedor=Coblto Tecnologia EPP, data=2026-02-13, mês=nan, valor=14.3.
