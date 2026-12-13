# Guia de leitura

> **Em resumo**
> - Este guia diz **por onde começar** e **em que ordem ler** o projeto.
> - São 4 etapas: o problema, a solução, o código e as evidências.
> - Leitura completa: cerca de **1h30**. Só a visão geral (etapas 1 e 2): 35 minutos.

**Nesta página:** [Como ler no VS Code](#como-ler-no-vs-code) · [Etapa 1](#etapa-1-o-problema) · [Etapa 2](#etapa-2-a-solução) · [Etapa 3](#etapa-3-o-código) · [Etapa 4](#etapa-4-as-evidências) · [Glossário](#glossário)

---

## Como ler no VS Code

| Atalho | Para quê |
|---|---|
| `Ctrl+Shift+V` | Abre um arquivo `.md` formatado (com tabelas e links clicáveis) |
| `Ctrl+K` e depois `V` | Abre a versão formatada ao lado do texto |
| `Ctrl+P` | Abre qualquer arquivo pelo nome |
| `Ctrl+Shift+O` | Lista as funções do arquivo Python aberto |
| `F12` | Vai para onde uma função foi definida |
| `Alt+←` | Volta para onde você estava |

**Dica:** em arquivos Python, o painel **Estrutura** (Outline), na barra lateral do Explorador, mostra as funções do arquivo como um índice. Passe o mouse sobre o nome de uma função para ver a explicação dela.

---

## Etapa 1: o problema

*Cerca de 15 minutos.*

| # | Arquivo | O que observar |
|---|---|---|
| 1 | [README.md](README.md) | Os resultados e o desenho geral, em uma página |
| 2 | `politica_atendimento.md`, na base do case | As 6 regras originais: tudo o que o agente faz parte daqui. A base não está no repositório; veja [onde colocá-la](README.md#passo-2-colocar-a-base-no-lugar) |
| 3 | [output/predicoes.csv](output/predicoes.csv) | O entregável. Veja umas 5 linhas de cada ação (enviar, pedir, escalar) |

---

## Etapa 2: a solução

*Cerca de 20 minutos.*

| # | Arquivo | O que observar |
|---|---|---|
| 4 | [docs/decisoes_arquitetura.md](docs/decisoes_arquitetura.md) | O princípio "a IA interpreta, o código decide" e a tabela de decisão |
| 5 | [docs/relatorio_qualidade_dados.md](docs/relatorio_qualidade_dados.md) | Os defeitos da base e como cada um foi tratado |

---

## Etapa 3: o código

*Cerca de 40 minutos.* Leia na ordem em que **um pedido percorre o sistema**.

### 3a. O agente: um pedido do começo ao fim

| # | Arquivo | O que procurar |
|---|---|---|
| 6 | [src/agente/executar.py](src/agente/executar.py) | A função `processar`: as etapas de cada pedido, incluindo a conferência pela IA |
| 7 | [src/agente/pedidos.py](src/agente/pedidos.py) | Como CSV, Slack e e-mail viram o mesmo formato |
| 8 | [src/agente/extracao.py](src/agente/extracao.py) | Como o texto vira fornecedor, data e valor |
| 9 | [src/agente/motor.py](src/agente/motor.py) | **O coração:** a função `decidir`, com as 6 regras em ordem |
| 10 | [src/agente/respostas.py](src/agente/respostas.py) | O texto da resposta e o guarda-corpo (`verificar_resposta`) |
| 11 | [src/agente/llm.py](src/agente/llm.py) | Onde o LLM entra e como cada campo que ele devolve é conferido no texto |
| 11a | [src/agente/conferencia.py](src/agente/conferencia.py) | Como a leitura da IA é comparada com a das regras, e por que ela só acrescenta cautela |
| 11b | [src/agente/ollama.py](src/agente/ollama.py) | Como o mesmo código roda com um modelo local gratuito |

### 3b. A preparação dos dados (roda antes do agente)

| # | Arquivo | O que procurar |
|---|---|---|
| 12 | [src/comprovantes/consolidar.py](src/comprovantes/consolidar.py) | O fluxo geral e a recuperação de campos (`recuperar_campos`) |
| 13 | [src/comprovantes/parsers.py](src/comprovantes/parsers.py) | Os leitores de XML, TXT e Excel quebrados |
| 14 | [src/comprovantes/normalize.py](src/comprovantes/normalize.py) | A padronização de datas, valores, CNPJ e centros de custo |

### 3c. Os testes, como exemplos

| # | Arquivo | O que procurar |
|---|---|---|
| 15 | [tests/test_motor.py](tests/test_motor.py) | Um teste por regra: é o jeito mais rápido de ver cada regra funcionando |
| 15b | [tests/test_llm.py](tests/test_llm.py) | Como cada campo inventado pelo LLM é descartado |
| 15b2 | [tests/test_conferencia.py](tests/test_conferencia.py) | O que acontece quando a IA e as regras divergem |

Os outros testes seguem a mesma divisão por etapa: `test_extracao.py`, `test_respostas.py`, `test_parsers.py` e `test_normalize.py`. A base pequena usada por todos fica em `conftest.py`.

### 3d. A avaliação (mede o agente; não roda em produção)

| # | Arquivo | O que procurar |
|---|---|---|
| 15c | [src/avaliacao/validar.py](src/avaliacao/validar.py) | Validação cruzada e os 7 testes de robustez |
| 15d | [src/avaliacao/avaliar_llm.py](src/avaliacao/avaliar_llm.py) | Como as frases que o regex não entende são geradas |
| 15e | [src/avaliacao/comparar_ia.py](src/avaliacao/comparar_ia.py) | Como a IA é comparada com o regex nos mesmos 200 pedidos |
| 15f | [src/avaliacao/avaliar_conferencia.py](src/avaliacao/avaliar_conferencia.py) | Alarmes falsos e erros detectados pela segunda leitura |

---

## Etapa 4: as evidências

*Cerca de 15 minutos.*

| # | Arquivo | O que observar |
|---|---|---|
| 16 | [docs/validacao.md](docs/validacao.md) | Como sabemos que funciona, além do gabarito |
| 16b | [docs/relatorio_erros.md](docs/relatorio_erros.md) | Os erros encontrados, a causa de cada um e o que impede que voltem |
| 17 | [output/validacao/amostra_revisao.md](output/validacao/amostra_revisao.md) | 30 pedidos fora do gabarito, com as evidências de cada decisão |
| 17b | [output/validacao/plano_b/rodada3_qwen2.5-1.5b.md](output/validacao/plano_b/rodada3_qwen2.5-1.5b.md) | O plano B com LLM em ação: o envio indevido (caso 4) que levou à última correção |
| 18 | [docs/estimativa_custo.md](docs/estimativa_custo.md) | Custo e horas economizadas |
| 19 | [docs/registro_uso_ia.md](docs/registro_uso_ia.md) | Como a IA foi usada e o que foi aceito, revisto ou rejeitado |

---

## Glossário

| Termo | Significado |
|---|---|
| **Protocolo** | Identificador único do pagamento, como `PAG-2026-012345` |
| **Centro de custo** | Código da área que pagou (`CC-MKT-07`). Define quem pode receber o comprovante |
| **2ª via** | Reemissão do mesmo comprovante. Conta como o mesmo pagamento, e vale a mais recente |
| **Escalar** | Encaminhar o pedido a um analista humano |
| **Guarda-corpo** | Verificação final que bloqueia qualquer resposta com dado bancário exposto |
| **Regex** | Padrão de texto usado para extrair informações de frases |
| **Fuzzy** | Comparação aproximada de nomes, para aceitar erros de digitação |
| **LLM** | Modelo de linguagem; aqui, o Claude |
| **Gabarito** | Os 200 pedidos de treino com a resposta correta, fornecidos no case |
| **Segunda leitura** | A IA relê os pedidos de risco sem ver o que as regras acharam; o código compara |
| **Plano B** | O LLM lê sozinho o pedido que o regex não entende |

---

[Começar pelo README →](README.md)
