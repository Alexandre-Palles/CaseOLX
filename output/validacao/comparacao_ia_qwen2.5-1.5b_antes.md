# Regex x IA nos mesmos 200 pedidos com gabarito

Gerado por `python -m src.avaliacao.comparar_ia`. Modelo: `qwen2.5:1.5b` (ollama).
As três versões usam o mesmo motor de regras; muda só quem lê o pedido.

| Medida | Regex (entregue) | IA com validações | IA sem validações |
|---|---|---|---|
| Acerto da ação | 200/200 (100,0%) | 145/200 (72,5%) | 54/200 (27,0%) |
| — quando o certo é enviar | 100/100 (100,0%) | 50/100 (50,0%) | 0/100 (0,0%) |
| — quando o certo é pedir informação | 50/50 (100,0%) | 50/50 (100,0%) | 7/50 (14,0%) |
| — quando o certo é escalar | 50/50 (100,0%) | 45/50 (90,0%) | 47/50 (94,0%) |
| Envios com o comprovante certo | 100/100 (100,0%) | 50/100 (50,0%) | 0/100 (0,0%) |
| Envios indevidos (o certo era não enviar) | 0 | 0 | 1 |
| Envios do comprovante errado | 0 | 0 | 0 |

Pedidos sem resposta da IA, fora da conta: 0.

## Uso da IA

| Item | Valor |
|---|---|
| Tempo por pedido (média) | 22,2 s |
| Tempo total | 74 min |
| Tokens de entrada / saída | 61420 / 13336 |
