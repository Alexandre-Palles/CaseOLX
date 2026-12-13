# Agente de comprovantes de pagamento

**Case Next AI.** Um agente que atende pedidos de comprovante de pagamento feitos ao time financeiro.

> **Em resumo**
> - Recebe pedidos por **CSV, Slack e e-mail** e decide entre **enviar**, **pedir informação** ou **escalar**.
> - Segue as **6 regras** da política de atendimento. A principal: nunca enviar a quem não tem permissão.
> - Resultado no treino: **100% de acerto** e **0 envios indevidos**.
> - Princípio: **a IA interpreta, o código decide.** Regras e IA leem o pedido em separado; se divergem, uma pessoa confere antes do envio.

📖 **Primeira vez aqui?** Comece pelo [Guia de leitura](GUIA_DE_LEITURA.md), que diz em que ordem ler os arquivos.

**Nesta página:** [Resultados](#resultados) · [Como funciona](#como-funciona) · [Como rodar](#como-rodar) · [Organização](#organização) · [Escopo](#escopo) · [Documentos](#documentos)

> Dados 100% fictícios. A base do case (`base_candidato.zip`) **não** está neste repositório. Veja [Como rodar](#como-rodar).

---

## Resultados

### Qualidade das decisões

| Métrica | Valor |
|---|---|
| Acerto da ação no treino (200 pedidos) | **100%** |
| Envios do treino com protocolo e arquivo corretos (100 envios) | **100%** |
| **Envios indevidos no treino** (100 pedidos que não deviam ser enviados) | **0** |
| Testes de robustez nos 8.000 pedidos | **0 falhas**, incluindo 15.893 variações de nome abreviado |
| Segunda leitura pela IA, nos pedidos de risco | **809 conferidos**: 784 confirmados, 25 com leitura incompleta, nenhuma divergência ([detalhes](docs/validacao.md#6-segunda-leitura-pela-ia)) |
| Plano B com LLM, em frases que o regex não entende | **25% → 96,7%** de acerto, **0 envios indevidos** na versão final ([detalhes](docs/validacao.md#4-plano-b-com-llm)) |
| IA local lendo os mesmos 200 pedidos, no lugar do regex | **99,0%** de acerto com as validações, **45,5%** sem elas ([detalhes](docs/validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos)) |
| Testes automatizados | **83 passando** |

Os 200 pedidos de treino também serviram para desenvolver. Por isso, o 100% neles não garante o mesmo resultado nos demais: com 95% de confiança, o acerto real em pedidos parecidos fica acima de 98,5% ([como ler](docs/validacao.md#1-validação-cruzada-no-treino)).

### Volume processado

| Item | Quantidade |
|---|---|
| Pedidos | 8.000: 3.999 enviar · 2.000 pedir · 2.001 escalar |
| Arquivos de comprovante | 175, em 6 layouts diferentes |
| Registros lidos | 149.997, que formam 147.206 pagamentos |
| Tipos de defeito tratados | cerca de 40, todos registrados |

### Impacto estimado

De cerca de **800 h** para cerca de **142 h** de trabalho manual por mês, com o volume da base: 8.000 pedidos, 400 por dia útil (**−82%**).

**Entregável:** [`output/predicoes.csv`](output/predicoes.csv), com as colunas `id_pedido`, `acao`, `protocolo`, `arquivo`, `justificativa` e `resposta_rascunho`. Traz os 8.000 pedidos: os 7.800 sem gabarito e os 200 de treino.

---

## Como funciona

O projeto tem duas partes:

**1. Preparação dos dados** (roda uma vez por carga de arquivos)

```
175 arquivos  →  ler  →  padronizar  →  recuperar campos  →  1 registro por pagamento
```

**2. Agente** (roda para cada pedido)

```
Pedido
  │
  ├─ 1. Entender    extrai fornecedor, data e valor do texto   (regex; LLM como plano B)
  ├─ 2. Buscar      encontra os pagamentos que batem
  ├─ 3. Decidir     aplica as 6 regras da política               (sempre em código)
  │     └─ Conferir a IA relê os pedidos de risco, sem ver a leitura das regras
  ├─ 4. Responder   redige a resposta em até 5 linhas            (template; LLM opcional)
  └─ 5. Verificar   bloqueia conta ou código de barras expostos
  │
  ▼
predicoes.csv
```

A IA trabalha junto das regras em três pontos:

1. **Segunda leitura:** relê os pedidos de risco sem ver o que as regras acharam. Se as duas leituras divergem, o envio vai para o início da fila de revisão humana.
2. **Plano B:** lê sozinha as frases que as regras não entendem.
3. **Reescrita** da resposta, opcional.

A decisão de enviar **nunca** depende dela. Tudo o que ela devolve precisa estar escrito no pedido, e ela só pode acrescentar cautela, nunca liberar um envio.

Detalhes: [Decisões de arquitetura](docs/decisoes_arquitetura.md).

---

## Como rodar

**Requisitos:** Python 3.11 ou superior (testado no 3.13).

### Passo 1. Criar o ambiente

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

No Linux ou macOS, troque `.venv\Scripts\python.exe` por `.venv/bin/python`.

> **Windows:** se o `pip` falhar com `ModuleNotFoundError: pip._internal`, o caminho da pasta é longo demais (limite de 260 caracteres). Use uma pasta com caminho curto, como `C:\dev\agente-comprovantes`.

### Passo 2. Colocar a base no lugar

Extraia `base_candidato.zip` para que exista esta pasta:

```
data/raw/base_candidato/
├── comprovantes/          xml/, txt/, excel/
├── pedidos/               pedidos.csv, slack_export.json, emails/
├── treino/                respostas_treino.csv
├── centros_de_custo.xlsx
└── politica_atendimento.md
```

### Passo 3. Preparar os dados

```powershell
.venv\Scripts\python.exe -m src.comprovantes.consolidar
```

Gera em `data/processed/`:

| Arquivo | Conteúdo |
|---|---|
| `pagamentos.csv` | Um registro por pagamento. É o que o agente consulta |
| `comprovantes.csv` | Todos os registros lidos, já padronizados |
| `defeitos.csv` | Cada defeito encontrado, linha a linha |

### Passo 4. Rodar o agente

```powershell
.venv\Scripts\python.exe -m src.agente.executar
```

Gera em `output/`:

| Arquivo | Conteúdo |
|---|---|
| `predicoes.csv` | **O entregável** |
| `predicoes_detalhe.csv` | Regra aplicada, confiança, sinais de risco, conferência da IA e ordem da revisão humana |

As leituras da IA estão guardadas em `output/ia/`, então este comando dá o mesmo resultado sem modelo instalado.

### Passo 5. Validar

```powershell
.venv\Scripts\python.exe -m src.avaliacao.validar
.venv\Scripts\python.exe -m pytest -q
```

- O primeiro comando roda a validação cruzada, os testes de robustez e sorteia a amostra para revisão ([detalhes](docs/validacao.md)).
- O segundo roda os testes automatizados. Eles não precisam da base nem de chave de API.

### Opcional: camada LLM

A camada funciona com dois provedores, escolhidos por `--provedor`:

| Provedor | Custo | Requisito |
|---|---|---|
| `anthropic` (padrão) | Pago, por token | Variável `ANTHROPIC_API_KEY`. Modelo em `CLAUDE_MODELO` (padrão: `claude-opus-5-5`) |
| `ollama` | Gratuito, roda no computador | [Ollama](https://ollama.com) instalado e `ollama pull qwen2.5:1.5b` |

| Comando | Efeito |
|---|---|
| `... -m src.agente.executar --conferir --provedor ollama` | A IA lê os pedidos de risco que ainda não têm leitura guardada |
| `... -m src.agente.executar --conferir --escopo todos` | A IA confere todos os pedidos ([custo](docs/estimativa_custo.md#3-produção)) |
| `... -m src.avaliacao.avaliar_conferencia` | Mede alarmes falsos e erros detectados na segunda leitura. Não chama o modelo |
| `... -m src.agente.executar --llm` | Liga o plano B de extração |
| `... -m src.agente.executar --llm --provedor ollama` | O mesmo, com o modelo local |
| `... -m src.agente.executar --llm-rascunhos` | Também reescreve as respostas de envio ([custo](docs/estimativa_custo.md)) |
| `... --llm-rascunhos --llm-limite 200` | Reescreve só os 200 primeiros, para medir custo |
| `... -m src.avaliacao.avaliar_llm --provedor ollama --limite 60` | Avalia o plano B com frases que o regex não entende ([resultado](docs/validacao.md#4-plano-b-com-llm)) |
| `... -m src.avaliacao.comparar_ia --provedor ollama` | Compara regex e IA nos 200 pedidos do gabarito ([resultado](docs/validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos)) |

---

## Organização

```
├── GUIA_DE_LEITURA.md     por onde começar
├── README.md              esta página
│
├── src/
│   ├── comprovantes/      PARTE 1: preparação dos dados
│   │   ├── parsers.py       lê XML, TXT e Excel
│   │   ├── normalize.py     padroniza datas, valores, CNPJ...
│   │   ├── cadastro.py      centros de custo, fornecedores, solicitantes
│   │   └── consolidar.py    junta tudo em 1 registro por pagamento
│   │
│   ├── agente/            PARTE 2: o agente
│   │   ├── executar.py      ponto de entrada: roda os 8.000 pedidos
│   │   ├── pedidos.py       lê CSV, Slack e e-mail
│   │   ├── extracao.py      etapa 1: entender o texto
│   │   ├── motor.py         etapas 2 e 3: buscar e decidir
│   │   ├── respostas.py     etapas 4 e 5: responder e verificar
│   │   ├── conferencia.py   a segunda leitura: compara a IA com as regras
│   │   ├── llm.py           a camada LLM (Claude ou modelo local)
│   │   └── ollama.py        adaptador para o modelo local gratuito
│   │
│   └── avaliacao/         AVALIAÇÃO: mede o agente (não roda em produção)
│       ├── validar.py       validação cruzada, robustez e amostra
│       ├── avaliar_llm.py   teste do plano B com frases novas
│       ├── comparar_ia.py   regex x IA nos 200 pedidos do gabarito
│       └── avaliar_conferencia.py  quanto vale a segunda leitura
│
├── tests/                 testes automatizados, um arquivo por etapa
├── docs/                  documentação
├── output/                resultados (predicoes.csv)
└── data/                  dados de entrada: onde colocar a base (ela fica fora do Git)
```

---

## Escopo

### O que foi feito

- Leitura dos 6 layouts, tolerante a arquivos quebrados, com cerca de 40 tipos de defeito tratados.
- Recuperação de campos faltantes e unificação das 2ª vias.
- Unificação dos três canais de pedido.
- Extração de fornecedor, data, mês, "ontem", valor exato ou aproximado e folha.
- Fornecedor encontrado mesmo com nome abreviado, em qualquer posição, ou com erro de digitação.
- Segunda leitura pela IA nos pedidos de risco, com comparação feita em código.
- As 6 regras em código, com justificativa e sinais de risco em cada decisão.
- Respostas com conta mascarada e verificação final.
- Camada LLM com validação da saída e contagem de tokens. Funciona com o Claude ou com um modelo local gratuito, e foi testada de verdade com frases que o regex não entende.
- Avaliação automática, validação cruzada e testes de robustez.

### O que ficou de fora

- **Envio real** por e-mail ou Slack, com o PDF anexo. O agente produz a decisão e o rascunho.
- **Interface para a fila de revisão humana.** Os casos ficam identificados em `predicoes_detalhe.csv`.
- **Reprocessamento** quando o solicitante responde a um pedido de informação.
- **Banco de dados e execução contínua.** No exercício, tudo roda em arquivos.
- **Recuperar valores ausentes** nos comprovantes: não há fonte confiável, então esses casos são escalados.

---

## Documentos

| Documento | Responde a |
|---|---|
| [Guia de leitura](GUIA_DE_LEITURA.md) | Por onde começar? |
| [Decisões de arquitetura](docs/decisoes_arquitetura.md) | Por que foi construído assim? |
| [Relatório de qualidade de dados](docs/relatorio_qualidade_dados.md) | Que problemas a base tinha e como foram tratados? |
| [Validação](docs/validacao.md) | Como sabemos que funciona? |
| [Relatório de erros](docs/relatorio_erros.md) | Que erros o agente cometeu e o que impede que voltem? |
| [Estimativa de custo](docs/estimativa_custo.md) | Quanto custa e quanto economiza? |
| [Registro do uso de IA](docs/registro_uso_ia.md) | Como a IA foi usada no desenvolvimento? |

---

[← Guia de leitura](GUIA_DE_LEITURA.md) · Próximo: [Decisões de arquitetura →](docs/decisoes_arquitetura.md)
