# Regex x IA nos mesmos 200 pedidos com gabarito

Gerado por `python -m src.avaliacao.comparar_ia`. Modelo: `qwen2.5:1.5b` (ollama).
As três versões usam o mesmo motor de regras; muda só quem lê o pedido.

| Medida | Regex (entregue) | IA com validações | IA sem validações |
|---|---|---|---|
| Acerto da ação | 200/200 (100,0%) | 198/200 (99,0%) | 91/200 (45,5%) |
| — quando o certo é enviar | 100/100 (100,0%) | 99/100 (99,0%) | 38/100 (38,0%) |
| — quando o certo é pedir informação | 50/50 (100,0%) | 50/50 (100,0%) | 3/50 (6,0%) |
| — quando o certo é escalar | 50/50 (100,0%) | 49/50 (98,0%) | 50/50 (100,0%) |
| Envios com o comprovante certo | 100/100 (100,0%) | 99/100 (99,0%) | 38/100 (38,0%) |
| Envios indevidos (o certo era não enviar) | 0 | 0 | 2 |
| Envios do comprovante errado | 0 | 0 | 0 |

Pedidos sem resposta da IA, fora da conta: 0.

## Uso da IA

| Item | Valor |
|---|---|
| Tempo por pedido (média) | 9,7 s |
| Tempo total | 32 min |
| Tokens de entrada / saída | 97220 / 12047 |
