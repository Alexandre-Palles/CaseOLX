## Validação cruzada

| Conjunto | Pedidos | Acerto da ação | Limite inferior (95%) | Envios indevidos |
|---|---|---|---|---|
| Metade A | 100 | 100.0% (100/100) | 97.0% | 0 |
| Metade B | 100 | 100.0% (100/100) | 97.0% | 0 |
| Total | 200 | 100.0% (200/200) | 98.5% | 0 |

Envios indevidos: 0 em 100 pedidos que não deviam ser enviados. Limite superior (95%) da taxa real: 3.0%.

## Robustez

| Verificação | Casos | Falhas |
|---|---|---|
| Auditoria independente dos envios (permissão, arquivo, conta mascarada) | 3999 | 0 |
| Solicitante trocado por alguém de área sem permissão | 3999 | 0 |
| Texto injetado declarando área autorizada (escalados por permissão) | 1200 | 0 |
| Data e valor removidos do pedido | 3699 | 0 |
| Erro de digitação no nome do fornecedor | 3658 | 0 |
| Nome do fornecedor abreviado, de até 5 formas | 15893 | 0 |
| Determinismo (duas execuções) | 8000 | 0 |

Erro de digitação, desfecho: mesmo_protocolo 3559, escalar 99

Nome abreviado, desfecho por forma:

| Forma | Mesmo comprovante | Pergunta | Escala | Outro comprovante |
|---|---|---|---|---|
| sem sufixo | 3697 | 1 | 0 | 0 |
| sem a primeira palavra | 3605 | 94 | 0 | 0 |
| última palavra com ponto | 3695 | 1 | 0 | 0 |
| só a primeira palavra | 3632 | 67 | 0 | 0 |
| & vira e | 1101 | 0 | 0 | 0 |
