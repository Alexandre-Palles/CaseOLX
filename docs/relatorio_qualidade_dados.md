# Relatório de qualidade de dados

> **Em resumo**
> - Os **175 arquivos** de comprovante vêm de sistemas diferentes, e **todos têm algum defeito**.
> - Foram lidos **149.997 registros**; 21,5% tinham pelo menos um campo com problema.
> - Cerca de **40 tipos de defeito** foram tratados. Nada é descartado em silêncio: tudo vai para `data/processed/defeitos.csv`.
> - O que não tem conserto confiável (valor ausente, por exemplo) leva o pedido a ser **escalado**, nunca adivinhado.

**Nesta página:** [1. Números gerais](#1-números-gerais) · [2. Defeitos de leitura](#2-defeitos-de-leitura) · [3. Defeitos nos campos](#3-defeitos-nos-campos) · [4. Duplicidades](#4-duplicidades) · [5. Efeito no agente](#5-efeito-no-agente) · [6. Limitações](#6-limitações)

---

## 1. Números gerais

### O que foi lido

| Indicador | Valor |
|---|---|
| Arquivos | 175 (100 XML, 50 TXT, 25 Excel) |
| Registros lidos | 149.997 de 150.000 esperados |
| Registros perdidos | 3 fragmentos cortados no fim de XMLs quebrados |
| Pagamentos distintos | 147.206 |
| Registros com algum defeito | 32.211 (21,5%) |

### Registros por layout

| Layout | Registros |
|---|---|
| XML versão 1 | 27.482 |
| XML versão 2 | 22.509 |
| TXT com `;` | 19.999 |
| TXT de largura fixa | 15.000 |
| TXT com `\|` | 14.999 |
| Excel | 50.008 |

### O que sobrou sem conserto

| Situação | Quantidade |
|---|---|
| Registros sem protocolo | 947 |
| Pagamentos sem valor | 1.451 |
| Pagamentos sem data | 20 |
| Pagamentos sem centro de custo | 31 |

**Conferência com o gabarito:** nos 100 casos de "enviar" do treino, o arquivo escolhido pelo tratamento é o mesmo do gabarito em 100 de 100.

---

## 2. Defeitos de leitura

Problemas na estrutura dos arquivos, antes de olhar os campos.

### XML

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Arquivo não abre num leitor comum | 10 arquivos | Lido registro a registro: um erro perde 1 registro, não o arquivo |
| `&` sem escape (`Silva & Araújo`) | 422 | Corrigido antes da leitura |
| Tag sem fechamento | 6 | Campos lidos mesmo assim |
| Arquivo cortado no meio | 3 | O fragmento final é descartado e registrado |
| Duas versões de layout no mesmo arquivo | vários | Layout identificado registro a registro |

### TXT

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Acentuação em Latin-1 em vez de UTF-8 | 8 arquivos | Detectada e convertida |
| Dois campos colados (`R$ 4.101,12Cobalto…`) | 92 | Separados pelo formato esperado de cada campo |
| Separador duplicado (`\|\|`) | 68 | Campo vazio extra removido |
| Linha mais curta que o layout fixo | 64 | Lidos os campos disponíveis |
| Linha em branco | 98 | Ignorada |
| Cabeçalho repetido no meio | 9 | Ignorado |
| Sem a linha final de total | 34 arquivos | Registrado. Quando existe, o total é conferido |
| Linha impossível de consertar | 1 | Descartada e registrada |

### Excel

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Cabeçalho fora da linha 1 | 39 abas | Procurado nas 15 primeiras linhas |
| Colunas com nomes diferentes (`ID`, `Protocolo`…) | todas | Reconhecidas por lista de sinônimos |
| Linha de total no fim da aba | 32 | Descartada e registrada |
| Abas auxiliares | — | Ignoradas |

---

## 3. Defeitos nos campos

Cada correção fica registrada no log, com o código do defeito e o registro afetado.

### Data

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| 7 formatos diferentes (`2026-07-02`, `08-jun-2026`, `26/02/26`, número do Excel…) | 15.230 só do Excel | Convertidos para um formato único |
| Ano errado (2016, 2027, 2062) | 465 | Trocado por 2026: todo protocolo é `PAG-2026-…` |
| Dia e mês trocados (`11/13/2026`) | 43 | Invertidos quando só a inversão é uma data válida |
| Data impossível (`30/02/2026`) | 535 | Tratada como ausente |
| Data ausente | 1.205 | Copiada de outra cópia ou deduzida pelos protocolos vizinhos |
| Data incoerente com os vizinhos | 36 | Corrigida pelos vizinhos |

**Resultado:** 1.706 datas recuperadas; 20 pagamentos ficaram sem data.

### Valor

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Formatos mistos (`R$ 26.713,30`, `5941.69`…) | — | Convertidos |
| Valor negativo | 454 | Usado o valor positivo |
| Valor zero ou ausente | 1.470 | Copiado de outra cópia, quando existe |

**Resultado:** 1.451 pagamentos continuam sem valor. **Valor nunca é inventado.**

### Protocolo

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Sem hífens (`PAG2026139293`) | 15.000 | Padronizado |
| Ausente ou cortado | 950 | Recuperado de cópia idêntica em 3 casos |

### CNPJ e nome do fornecedor

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Letra "O" no lugar do zero | 638 | Corrigido |
| CNPJ ausente ou incompleto | 2.499 | Deduzido pelo nome em 2.446 casos |
| Nome escrito diferente do cadastro | 2.393 | Usado o nome oficial do cadastro |
| Fornecedor fora do cadastro | 1.277 | Mantido e sinalizado |

### Centro de custo

| Defeito | Ocorrências | Tratamento |
|---|---|---|
| Formato errado (`CCJUR05`, `JUR-05`) | 989 | Padronizado para `CC-JUR-05` |
| Código que não existe (`CC-RH-99`) | 1.479 | Tratado como ausente |
| Ausente | 1.591 | Usado o centro de custo padrão do fornecedor (regra 2) |

**Por que o padrão do fornecedor é confiável:** quando o comprovante tem centro de custo válido, ele é igual ao padrão do fornecedor em **99,2%** dos casos.

### Forma de pagamento e via

| Campo | Variações encontradas | Padronizado para |
|---|---|---|
| Forma | `Transferência PIX`, `Transf. TED`, `Bol.` | PIX, TED ou BOL |
| Via | `1ª via`, `2`, `<segundaVia/>` | 1 ou 2 |

---

## 4. Duplicidades

| Situação | Pagamentos | Tratamento |
|---|---|---|
| 2ª via do mesmo protocolo | 1.000 | Mesmo pagamento; vale a 2ª via (regra 3) |
| Cópia idêntica | 1.344 | Mesmo pagamento |
| Cópias com dados diferentes | 0 | — |

**Premissa:** nas cópias idênticas, o gabarito não diz qual arquivo citar. Usamos o registro com menos defeitos e, em empate, a ordem de leitura. Isso muda só a coluna `arquivo`, nunca a decisão.

---

## 5. Efeito no agente

| Situação no comprovante | O que o agente faz |
|---|---|
| Falta o campo citado no pedido | O comprovante não serve; se nada servir, o pedido é escalado |
| Sem protocolo | Entra na busca, mas nunca é enviado: é escalado |
| Centro de custo desconhecido | Escalado, porque não há como checar a permissão |
| Algum dado deduzido | Envio marcado com sinal de risco em `predicoes_detalhe.csv` |

---

## 6. Limitações

- **Datas deduzidas pelos vizinhos:** supõem que os protocolos seguem a ordem do tempo, o que valeu em toda a base.
- **1.451 pagamentos sem valor:** pedidos que só citam o valor e caem num deles são escalados. É conservador de propósito.
- **Centro de custo padrão do fornecedor:** acerta 99,2%. O risco que sobra fica restrito a comprovantes sem centro de custo legível.

---

[← Decisões de arquitetura](decisoes_arquitetura.md) · [Guia de leitura](../GUIA_DE_LEITURA.md) · Próximo: [Validação →](validacao.md)
