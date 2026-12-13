# Decisões de arquitetura

> **Em resumo**
> - A decisão de enviar é **sempre tomada por regras em código**.
> - A IA trabalha **junto das regras**: faz uma segunda leitura dos pedidos de risco, e o código compara as duas.
> - Os dados são preparados **uma vez**, antes do agente, e todo defeito é registrado.
> - A busca é **estrita**: um comprovante só serve se bater em tudo o que o pedido cita.
> - Humanos entram onde está o risco: escalados, envios de baixa confiança e divergências entre a IA e as regras.

**Nesta página:** [Princípio](#princípio) · [1. Visão geral](#1-visão-geral) · [2. Preparar os dados](#2-preparar-os-dados) · [3. Entender o pedido](#3-entender-o-pedido) · [4. Decidir](#4-decidir) · [5. Responder](#5-responder) · [6. Revisão humana](#6-revisão-humana) · [7. Tecnologia](#7-tecnologia)

Cada decisão abaixo segue o formato **O quê · Por quê · Alternativa descartada**.

---

## Princípio

**A IA interpreta, o código decide.**

Enviar um comprovante é uma decisão de compliance, e o custo dos erros é desigual:

- perguntar sem necessidade é só um incômodo;
- enviar a quem não tem permissão é um incidente.

Por isso a decisão fica em regras explícitas, auditáveis e testadas. O LLM entra onde a dúvida é de **linguagem** (o que a pessoa quis dizer), nunca onde é de **política** (quem pode receber).

---

## 1. Visão geral

```
PREPARAÇÃO (1 vez por carga)              AGENTE (para cada pedido)
─────────────────────────────             ─────────────────────────────
175 arquivos, 6 layouts                   Pedido (CSV, Slack ou e-mail)
        │                                         │
   ler e padronizar                        1. Entender   ← LLM como plano B
        │                                         │
   recuperar campos                        2. Buscar
        │                                         │
   1 registro por pagamento ──────────►    3. Decidir    ← 6 regras em código
   (pagamentos.csv)                               │        └─ IA relê os pedidos de risco
                                           4. Responder  ← LLM opcional
                                                  │
                                           5. Verificar  ← guarda-corpo
                                                  │
                                           predicoes.csv
```

---

## 2. Preparar os dados

### Preparação separada do agente

- **O quê:** `src/comprovantes/` lê os 175 arquivos uma vez e gera uma tabela limpa, com um registro por pagamento, e um log de defeitos.
- **Por quê:** a decisão só é boa se a base for boa. Separando, cada defeito pode ser testado e documentado, e o agente consulta uma tabela pronta em milissegundos.
- **Alternativa descartada:** procurar nos arquivos brutos a cada pedido. É lento e espalha o tratamento de defeitos pelo agente.

### Leitura tolerante, registro a registro

- **O quê:** o XML é lido registro por registro; o TXT tem conserto de separadores; o Excel procura o cabeçalho e reconhece nomes diferentes de coluna.
- **Por quê:** 10 XMLs não abrem num leitor comum. Descartá-los perderia cerca de 5 mil registros por causa de um `&` ou de uma tag aberta.
- **Alternativa descartada:** o modo "recuperar" da biblioteca `lxml`. Ele conserta em silêncio e pode juntar dois registros num só, sem deixar rastro.

### Recuperação de campos faltantes

- **O quê:** campos vazios são preenchidos com outras cópias do mesmo pagamento e com a sequência dos protocolos, que é cronológica.
- **Por quê:** recupera 1.706 datas sem inventar nada. Toda recuperação fica registrada.
- **O que não fizemos:** inferir valor. Não há fonte confiável, e um valor inventado poderia ligar um pedido ao pagamento errado.

---

## 3. Entender o pedido

### Regras e IA leem em separado, e o código compara

- **O quê:** nos pedidos de risco, a IA lê o mesmo texto do zero, sem ver o que o regex achou. O código (`conferencia.py`) compara fornecedor, data e valor das duas leituras.

  | Resultado | O que acontece com um envio |
  |---|---|
  | As duas leituras batem | Segue na revisão dos sinais de risco, no fim da fila |
  | A IA não leu algum campo | Revisão normal |
  | **As leituras divergem** | **Início da fila de revisão**, com o campo divergente indicado |

- **Quais pedidos:** envios com sinal de risco (509) e fornecedores não encontrados (300). Com um modelo em nuvem, `--escopo todos` confere os 8.000.
- **Por quê:** regex e modelo de linguagem erram de formas diferentes. Quando dois leitores independentes concordam, a chance de os dois terem errado o mesmo campo é pequena.
- **Decisão revista:** na primeira versão, a IA só era chamada se o regex não entendesse o pedido. Como ele entendeu os 8.000, ela nunca atuava na base do case.
- **Limites da IA:** ela não muda a ação, não libera envio e não vê a permissão. Um erro dela custa uma conferência a mais, nunca um comprovante para a pessoa errada.
- **Reprodutível:** as leituras ficam guardadas em `output/ia/`. Rodar de novo dá o mesmo resultado, com ou sem modelo instalado.
- **Alternativa descartada:** deixar a divergência mudar a ação automaticamente. O resultado passaria a depender do modelo, e uma pessoa já confere esses casos.

### Regex primeiro, LLM como plano B

- **O quê:** `extracao.py` reconhece os modelos de frase dos pedidos. Quando não entende o pedido (função `precisa_llm`), `llm.py` pede ao modelo os campos num formato JSON fixo.
- **Quando o LLM é chamado:**
  - o regex não achou o fornecedor nem a palavra "folha";
  - ou achou o fornecedor, mas nenhuma data ou valor, e o texto tem números num formato desconhecido ("22.07").
- **Por quê:** o regex entendeu os 8.000 pedidos, com custo zero e sempre com o mesmo resultado. O LLM fica para frases novas em produção.
- **Proteções no plano B:** tudo o que o LLM devolve **precisa estar escrito no pedido**.

  | Campo | Conferência |
  |---|---|
  | Nome do fornecedor | Aparece no texto |
  | Dia, mês e ano | Cada parte aparece no texto; o que não aparece é descartado (ano não citado vira 2026). Número de mês ou de dinheiro não vale como dia |
  | Valor | O LLM aponta o número, e o **código lê o número no texto** ("7.569,90" é sempre 7569,90) |
  | Valor aproximado | Só com palavras como "uns", "cerca de" ou "15 mil" |
  | Folha | Só com uma palavra como "folha" ou "salários", e se o pedido não cita um fornecedor |

  Além disso:
  - o LLM só **preenche** o que o regex não achou, nunca sobrescreve;
  - o texto do pedido é tratado como dado, não como instrução (proteção contra *prompt injection*);
  - um envio baseado em campos do LLM recebe o sinal `extraido_por_llm` e vai para a revisão humana.
- **Testado de verdade:** em frases que o regex não entende, o acerto foi de 25% para 96,7% na versão final, com 0 envios indevidos. As conferências acima nasceram dos erros de 4 rodadas de teste ([validação](validacao.md#4-plano-b-com-llm)).
- **Alternativa descartada:** o LLM extrair todos os pedidos. Testada nos 200 pedidos do gabarito, chegou a 99,0% com as validações, contra 100% do regex, e é milhares de vezes mais lenta ([comparação](validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos)).

### Provedor de LLM trocável

- **O quê:** a camada LLM aceita o Claude pela API ou um modelo local gratuito pelo Ollama (`--provedor`). O adaptador `ollama.py` imita a interface do cliente do Claude, então as validações são as mesmas.
- **Por quê:** testar o plano B sem custo de API no exercício e não depender de um único fornecedor.
- **Em produção:** o Claude. O modelo local, de 1,5 bilhão de parâmetros, serviu para testar sem custo.

### Fornecedor encontrado em 4 níveis

| Nível | Exemplo | Como funciona |
|---|---|---|
| 1. Nome exato | "Cobalto Soluções S.A." | Comparação sem acentos e maiúsculas |
| 2. Nome abreviado | "NuvemBR", "Horizonte", "Estrela Repres." | Todos os fornecedores que contêm essas palavras, inteiras e na mesma ordem, em qualquer posição |
| 3. Erro de digitação | "Vaguarda" | No máximo **1 letra** diferente em **cada palavra** |
| 4. Abreviado e com erro | "Horizomte" | O nível 3 aplicado a cada trecho da razão social, só para nomes com 6 letras ou mais |

- **Nome abreviado ambíguo:** se vários fornecedores servem, a data e o valor desempatam. Se a dúvida continua, o agente pergunta.
- **Só palavras inteiras:** "Faro" não encontra "Faróis".
- **Nome completo não é aproximado:** "Horizonte Ltda" tem sufixo; se não existe, o pedido é escalado.
- **Decisão revista:** antes, bastava o nome inteiro ter 88% de semelhança. Isso aproximava "Oásis Comércio" de "Cais Comércio", que é outro fornecedor ([relatório de erros](relatorio_erros.md)).
- Se o nome não existe ("Sirius Comunicação"), o pedido é escalado (regra 5).

---

## 4. Decidir

### Busca estrita

- **O quê:** um comprovante só é candidato se bater em **todos** os campos citados no pedido.

  | O pedido cita | O comprovante precisa ter |
  |---|---|
  | Data | A mesma data |
  | Mês | Data nesse mês |
  | Valor exato | O mesmo valor (diferença máxima de R$ 0,01) |
  | Valor aproximado ("uns 15,4 mil") | Valor nessa faixa (±R$ 50) |

- **Por quê:** a política diz "não aproxime".
- **Decisão revista com dados:** a primeira versão aceitava um comprovante sem o campo pedido. Isso causou 21 erros no treino. Com a busca estrita, o acerto foi de 89,5% para 100%.

### A tabela de decisão

O motor (`motor.py`, função `decidir`) testa nesta ordem, e a primeira condição verdadeira decide:

| # | Situação | Ação | Regra |
|---|---|---|---|
| 0 | Solicitante fora do cadastro | Escalar: não há como verificar a permissão | — |
| 1 | Pedido de folha de pagamento | Enviar se RH ou Finanças; senão escalar | 1 |
| 2 | Fornecedor não existe | Escalar | 5 |
| 3 | Só cita o fornecedor, que tem vários pagamentos | Pedir data ou valor | 6 |
| 4 | Nenhum comprovante bate | Escalar | 5 |
| 5 | Mais de um pagamento possível | Pedir data ou valor | 3 |
| 6 | Um só candidato, mas sem protocolo, ou o pedido cita um valor que não pôde ser lido | Escalar | 5 |
| 7 | Um só candidato | Enviar se a área for a dona do centro de custo; senão escalar | 2 |

Dois detalhes importantes:

- **A área do solicitante vem do cadastro**, nunca do texto. Ninguém consegue "se declarar" de outra área.
- **A dúvida (linha 5) vem antes da permissão (linha 7)**, para a pergunta ao solicitante não revelar de que área é o pagamento.

---

## 5. Responder

### Resposta com guarda-corpo

- A resposta sai de um modelo de texto pronto, com no máximo 5 linhas.
- A conta aparece só com os **4 últimos dígitos**; o boleto, **sem código de barras** (regra 4).
- A função `verificar_resposta` confere todo texto antes de sair:

  | Se encontrar | Resultado |
  |---|---|
  | Conta completa ou código de barras | Reprovado |
  | Mais de 5 linhas | Reprovado |
  | Protocolo de um pagamento que não foi enviado | Reprovado |

- Se o texto do LLM for reprovado, volta o texto padrão. Se o texto padrão for reprovado, a execução **para**, porque isso seria um bug.

### O que vai para cada pessoa

| Para quem | O que recebe |
|---|---|
| Solicitante | Só a resposta, sem detalhes internos |
| Analista (em `predicoes.csv`) | Protocolo e arquivo, inclusive nos escalados |
| Revisão (em `predicoes_detalhe.csv`) | Regra aplicada, confiança, sinais de risco, conferência da IA e ordem da fila |

---

## 6. Revisão humana

| Ponto | Quando acontece | O que o humano faz |
|---|---|---|
| Fila de escalados | Sem permissão, sem comprovante, sem protocolo ou com valor ilegível no pedido | Analisa com protocolo, arquivo e motivo prontos |
| Envio com divergência | A IA leu algo diferente das regras | Confere o campo indicado, antes de todos os outros |
| Envio de baixa confiança | 509 envios com nome ou valor aproximado, ou área deduzida | Aprova com um clique antes de sair |
| Pedido de informação | O solicitante responde | O pedido volta ao agente |
| Auditoria | Semanal, por amostra | Ajusta regras e limiares |
| Mudança de política | Nova regra de acesso | Muda `motor.py` e o teste; não há modelo para retreinar |

---

## 7. Tecnologia

| Escolha | Motivo | Alternativa |
|---|---|---|
| Python, pandas, openpyxl | Padrão para tabelas; lê o Excel como está | — |
| rapidfuzz | Comparação de nomes rápida | `difflib`, dezenas de vezes mais lento |
| SDK oficial do Claude | Resposta em JSON com formato garantido | Pedir "responda em JSON", frágil |
| Modelo e provedor configuráveis | Escolher entre qualidade e custo; testar de graça com o Ollama | Modelo fixo no código |
| Arquivos CSV | Fáceis de inspecionar no exercício | Banco de dados, em produção |

---

[← README](../README.md) · [Guia de leitura](../GUIA_DE_LEITURA.md) · Próximo: [Qualidade de dados →](relatorio_qualidade_dados.md)
