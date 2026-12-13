# Segunda leitura da IA: quanto ela ajuda

Gerado por `python -m src.avaliacao.avaliar_conferencia`. Modelo: `qwen2.5:1.5b`. A IA lê o pedido sem ver o que as regras acharam; o código compara as duas leituras.

## Alarme falso, nos 200 pedidos com gabarito

As regras leram certo todos eles, então toda divergência é alarme falso.

| Resultado | Pedidos |
|---|---|
| confirmou | 194 (97,0%) |
| incompleta | 6 (3,0%) |
| divergiu | 0 (0,0%) |

## Detecção de erros plantados nas regras

Em cada pedido com gabarito, a leitura das regras foi estragada de propósito, um campo por vez.

| Campo estragado | Testes | IA apontou o erro | IA avisou que não leu o campo | Não percebeu |
|---|---|---|---|---|
| fornecedor | 187 | 186 (99,5%) | 1 (0,5%) | 0 (0,0%) |
| data | 129 | 125 (96,9%) | 4 (3,1%) | 0 (0,0%) |
| valor | 140 | 139 (99,3%) | 1 (0,7%) | 0 (0,0%) |

## Conferência dos pedidos de risco da base

| Grupo | Conferidos | Confirmou | Incompleta | Divergiu |
|---|---|---|---|---|
| envio com sinal de risco | 509 | 484 (95,1%) | 25 (4,9%) | 0 (0,0%) |
| fornecedor não encontrado | 300 | 300 (100,0%) | 0 (0,0%) | 0 (0,0%) |

Pedidos ainda sem leitura da IA: 0.

Campos envolvidos: envio com sinal de risco, incompleta, valor: 22; envio com sinal de risco, incompleta, fornecedor: 3; envio com sinal de risco, incompleta, data: 1.
