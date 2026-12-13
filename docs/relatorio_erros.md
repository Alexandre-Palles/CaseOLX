# Relatório de erros encontrados

> **Em resumo**
> - Foram encontradas **13 causas de erro** ao longo do projeto: 7 nas regras, 5 na leitura da IA e 1 no texto da resposta. **Todas corrigidas**.
> - A de maior efeito fora do treino atingia **11 pedidos com nome abreviado** ("Horizonte" por "Mídia Horizonte S.A."). O gabarito não a mostrava: o acerto nele já era de 100%.
> - **Nenhum erro enviou um comprovante a uma área sem permissão.**
> - Cada correção tem um teste automático que impede o erro de voltar.

**Nesta página:** [1. Resumo](#1-resumo) · [2. Nomes abreviados](#2-nomes-abreviados) · [3. Nomes parecidos](#3-nomes-parecidos-tratados-como-iguais) · [4. Outros erros das regras](#4-outros-erros-das-regras) · [5. Erros da IA](#5-erros-da-ia) · [6. Como evitar](#6-o-que-impede-que-voltem) · [7. O que continua em aberto](#7-o-que-continua-em-aberto)

---

## 1. Resumo

| # | Erro | Onde | Pedidos afetados | Como foi encontrado | Situação |
|---|---|---|---|---|---|
| 1 | Comprovante sem o dado pedido era aceito | Regras | 21 no treino | Gabarito | Corrigido |
| 2 | Nome no começo da razão social não encontrado ("NuvemBR") | Regras | 1 no treino | Gabarito | Corrigido |
| 3 | **Nome no meio ou no fim não encontrado** ("Horizonte") | Regras | **11 na base** | Avaliação da solução | Corrigido |
| 4 | **Nomes parecidos tratados como iguais** ("Oásis" e "Cais") | Regras | 2 na base, sem efeito na ação | Teste de nomes abreviados | Corrigido |
| 5 | Dado inventado pela IA (mês, dia, ano) | IA | 12 de 60 no teste, 1 envio indevido | Rodada 1 | Corrigido |
| 6 | Valor exato lido como aproximado | IA | 5 de 60 no teste | Rodada 2 | Corrigido |
| 7 | "3º mês" lido como dia 3 | IA | 1 envio indevido no teste | Rodada 3 | Corrigido |
| 8 | "Vinte e oito" aceito como dia 20 | IA | 1 de 60 no teste | Rodada 4 | Corrigido |
| 9 | "7.569,90" lido como 7,57 | IA | 26 de 200 no teste | Regex x IA | Corrigido |
| 10 | Ponto duplo: "Granito S.A.." | Resposta | Só o texto | Leitura das respostas | Corrigido |
| 11 | Programa parava se o único registro compatível não tinha protocolo | Regras | Nenhum na base | Revisão do código | Corrigido |
| 12 | Folha sem protocolo seria enviada a RH ou Finanças | Regras | Nenhum na base | Revisão do código | Corrigido |
| 13 | Valor sem centavos ("R$ 9000") era ignorado | Regras | Nenhum na base | Revisão do código | Corrigido |

**Como ler:** os erros 5 a 9 aconteceram em testes separados. Nenhum chegou ao `predicoes.csv`. "Envio indevido", nesses testes, foi enviar quando o certo era perguntar.

---

## 2. Nomes abreviados

**O que acontecia:** o agente só reconhecia um nome abreviado quando ele estava no **começo** da razão social. Nos outros casos, concluía que o fornecedor não existia e escalava.

| O pedido dizia | O fornecedor é | Posição |
|---|---|---|
| NuvemBR | NuvemBR Serviços de Nuvem Ltda | Começo: já funcionava |
| Horizonte | Mídia Horizonte S.A. | Meio: **falhava** |
| Faro | Pesquisa Mercado Faro Ltda | Fim: **falhava** |
| Almeida & Prado | Escritório Almeida & Prado Advogados | Meio: **falhava** |

**Efeito medido:** comparando os 8.000 pedidos antes e depois da correção, 11 mudaram de ação.

| Antes | Depois | Pedidos |
|---|---|---|
| Escalar | Enviar (um só pagamento batia, da área certa) | 5 |
| Escalar | Pedir informação (havia mais de um pagamento) | 6 |

**Gravidade:** média. O erro era para o lado seguro (uma pessoa recebia o caso), mas gerava trabalho manual e a ação errada.

**Por que o gabarito não mostrou:** nenhum dos 200 pedidos de treino abrevia o nome dessa forma com um pagamento correspondente.

**Correção:** o nome vale se todas as palavras dele aparecem na razão social, inteiras e na mesma ordem, em qualquer posição. Também passaram a valer "e" no lugar de "&" e palavras cortadas com ponto ("Repres.").

**Achado do mesmo teste:** 30 nomes da base aparecem sem sufixo ou com o sufixo incompleto, em 43 registros ("Tupã Transportes", "Tupã Transportes .A."). Um pedido com o nome curto parava nesse registro e não via o fornecedor completo. Foram 74 falhas no teste e nenhum pedido real afetado. Corrigido.

---

## 3. Nomes parecidos tratados como iguais

**O que acontecia:** para aceitar erros de digitação, bastava o nome inteiro ter 88% de semelhança. Quando a segunda palavra é comum, ela esconde a diferença da primeira:

| Pedido | Fornecedor aproximado | Letras diferentes | É o mesmo? |
|---|---|---|---|
| "Âmbr Telecom" | Âmbar Telecom | 1 | Sim |
| "Oásis Comércio" | Cais Comércio | 2 | **Não** |
| "Tufão Transportes" | Tupã Transportes | 2 | **Não** |

**Efeito medido:** os dois pedidos foram escalados, que é a ação certa, mas por sorte: nenhum pagamento único batia com o mês. Se o "Cais Comércio" tivesse um só pagamento em outubro, o agente enviaria o comprovante de outro fornecedor.

**Gravidade:** alta em potencial, sem efeito na base.

**Correção:** no máximo **1 letra** diferente em **cada palavra**. Os 432 envios com erro de digitação na base atendem a esse limite, e nenhum deixou de ser enviado.

**Na própria correção:** a primeira versão da regra dos nomes abreviados confundia "Marujo" com "Araújo" e mudava 13 pedidos para a ação errada. A comparação antes e depois mostrou o problema antes da entrega. O caso virou teste.

---

## 4. Outros erros das regras

- **Busca aceitando dado ausente (erro 1).** Um comprovante sem valor era aceito num pedido que citava o valor. Com a busca estrita, o acerto no treino foi de 89,5% para 100%.
- **Ponto duplo (erro 10).** Nomes terminados em "S.A." ganhavam um segundo ponto no fim da frase.
- **Registro sem protocolo (erros 11 e 12).** A regra era escalar, mas a verificação da resposta falhava nesse caso e parava o programa. No caminho da folha, a regra não era aplicada. Agora os dois casos são escalados.
- **Valor sem centavos (erro 13).** O agente só lia valores com centavos. Um pedido de "R$ 9000" com data era decidido só pela data, e podia sair um pagamento de outro valor. Agora, se o pedido cita um valor que não pôde ser lido, uma pessoa confere.

Os erros 11 a 13 apareceram numa revisão do código no fim do projeto, com pedidos inventados. Nenhum dos 8.000 pedidos caía neles, e o `predicoes.csv` não mudou.

Os defeitos dos **arquivos** recebidos, que são outra coisa, estão no [relatório de qualidade de dados](relatorio_qualidade_dados.md).

---

## 5. Erros da IA

O modelo local é pequeno e errou de várias formas. Todas levaram à mesma regra: **o que a IA devolve precisa estar escrito no pedido**, e quem lê números é o código.

| Erro | O que o código faz agora |
|---|---|
| Inventa mês, dia ou ano | Descarta o que não está no texto |
| Confunde o número do mês com o dia | Número de mês ou de dinheiro não vale como dia |
| Troca ponto de milhar por vírgula | Lê o número direto no texto |
| Chama de aproximado um valor exato | Só aceita com palavras como "uns" ou "cerca de" |

### A IA não estava atuando na base

**O que acontecia:** a IA era só um plano B, chamada quando o regex não entendia o pedido. Como ele entendeu os 8.000, ela foi acionada **zero** vezes fora dos testes.

**Correção:** agora ela trabalha junto das regras, como segunda leitora dos pedidos de risco. Resultado nos 809 pedidos: confirmou 784, deixou a leitura incompleta em 25 e não divergiu em nenhum ([detalhes](validacao.md#6-segunda-leitura-pela-ia)).

---

## 6. O que impede que voltem

As regras não são um modelo treinado: não existe "treinar de novo". O reforço vem de regras mais precisas e de testes que rodam a cada mudança.

| Proteção | O que cobre |
|---|---|
| **83 testes automáticos** (eram 64) | 9 novos para nomes, 7 para a segunda leitura e 3 para o que nunca sai sem conferência humana |
| **15.893 nomes abreviados** gerados da razão social | 0 falhas: nunca outro comprovante, nunca "não existe" |
| **3.658 erros de digitação** plantados | 0 envios de outro comprovante |
| **Segunda leitura pela IA** | Apontou de 96,9% a 99,5% dos erros de leitura plantados, sem alarme falso nos 200 pedidos do gabarito |
| **Revisão humana** | 509 envios com sinal de risco, com as divergências no início da fila |

**Aprendizado principal:** 100% no gabarito não significa ausência de erro. Os erros 3 e 4 só apareceram ao testar a base inteira e comparar as decisões antes e depois de cada mudança.

---

## 7. O que continua em aberto

- **Siglas e apelidos** que não usam as palavras da razão social não são reconhecidos. O pedido é escalado, que é o lado seguro.
- **Dois erros de digitação na mesma palavra** também levam a escalar.
- **43 registros com o nome sem sufixo:** se o pedido traz o nome completo, esses comprovantes não são encontrados e o pedido é escalado. Nenhum pedido da base cai nesse caso.
- **Data em formato desconhecido junto de um valor lido** ("22.07, 2.602,91"): o agente decide só pelo valor. A permissão continua valendo, e nenhum pedido da base tem esse formato.
- **O Claude não foi testado.** Os resultados da IA valem para o modelo local.

---

[← Validação](validacao.md) · [Guia de leitura](../GUIA_DE_LEITURA.md) · Próximo: [Estimativa de custo →](estimativa_custo.md)
