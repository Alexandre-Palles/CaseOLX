# Registro do uso de IA

> **Em resumo**
> - O **Claude Code** foi usado como par de programação em todo o exercício.
> - Dentro do agente, um **LLM** faz a segunda leitura dos pedidos de risco e é o plano B de extração: o Claude pela API ou, no exercício, um **modelo local gratuito** (Ollama).
> - Cada sugestão da IA foi **medida contra os dados** antes de entrar. Várias foram revistas ou rejeitadas.
> - As escolhas de projeto foram humanas: estão na seção 6.

**Nesta página:** [1. Ferramentas](#1-ferramentas) · [2. Como o trabalho foi feito](#2-como-o-trabalho-foi-feito) · [3. Aceito](#3-o-que-foi-aceito) · [4. Rejeitado ou revisto](#4-o-que-foi-rejeitado-ou-revisto) · [5. Validação](#5-validação-além-do-gabarito) · [6. Revisão humana](#6-revisão-humana) · [7. Prompts](#7-prompts-do-agente)

---

## 1. Ferramentas

| Ferramenta | Uso |
|---|---|
| **Claude Code** (app desktop, Claude Opus 5.5, plano Pro) | Explorar a base, escrever código e testes, analisar erros, documentar |
| **API do Claude** (SDK `anthropic`) | Dentro do agente: segunda leitura, plano B de extração e reescrita opcional das respostas. Provedor padrão, recomendado para produção |
| **Ollama + Qwen 2.5 1,5B** (local, gratuito) | Segunda leitura dos pedidos de risco ([resultado](validacao.md#6-segunda-leitura-pela-ia)) e teste real do plano B ([resultado](validacao.md#4-plano-b-com-llm)), sem custo de API |

**Dados enviados à IA:** no desenvolvimento, o Claude Code leu trechos da base (pedidos, comprovantes e gabarito), que são processados na nuvem da Anthropic. Nenhuma chave foi enviada, e todos os dados do case são fictícios. Dentro do agente, o modelo local roda na própria máquina. Se o Claude for ligado, vão à API só o texto dos pedidos e as respostas já mascaradas.

---

## 2. Como o trabalho foi feito

**Padrão seguido:** a IA propõe e executa; cada passo é conferido contra os dados antes do próximo.

| # | Etapa | O que foi pedido à IA |
|---|---|---|
| 1 | Entender o case | Ler o enunciado e propor um plano |
| 2 | Explorar a base | Baixar, extrair e mapear os arquivos, a política e o gabarito |
| 3 | Leitores de arquivo | Ler os três formatos, registrando cada defeito |
| 4 | Pausa para planejar | "Vamos dar um passo atrás… e me explique a solução" |
| 5 | Arquitetura | Escolher entre só regras e **híbrido**. Escolhido: híbrido |
| 6 | Agente | Extração, regras, avaliação e correções |
| 7 | Validação | Validação cruzada, testes de robustez e amostra |
| 8 | Documentação | Estes documentos, os slides e os comentários do código |
| 9 | Plano B de verdade | "O programa envolve IA, faz sentido a solução ficar consistente": testar o LLM com frases novas, sem custo de API |
| 10 | Regex x IA | "Testar a IA com a mesma massa de teste do plano determinístico": a IA local foi de 72,5% a 99,0% depois das correções, contra 100% do regex ([resultado](validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos)) |
| 11 | Avaliação crítica | "Avalie a solução seguindo os mesmos direcionamentos" da banca: achou 11 pedidos errados por nome abreviado |
| 12 | Reforço e IA junto das regras | "A ideia é que ela atue junto da parte determinística do programa": segunda leitura, testes de nomes abreviados e [relatório de erros](relatorio_erros.md) |

---

## 3. O que foi aceito

- **Preparar os dados antes do agente**, com um log de defeitos.
- **A IA interpreta, o código decide:** as 6 regras ficam em código.
- **Busca estrita**, depois de analisar os erros do treino.
- **Registros sem protocolo entram na busca, mas nunca são enviados.**
- **Centro de custo padrão do fornecedor** quando o comprovante não tem, depois de medir 99,2% de concordância.
- **Guarda-corpo na resposta**, que interrompe a execução se o texto padrão violar a regra 4.

---

## 4. O que foi rejeitado ou revisto

### Busca aceitando campo ausente → revertido
- **Problema:** um comprovante sem o campo pedido era aceito como compatível.
- **Evidência:** os 21 erros do treino tinham essa causa.
- **Resultado:** com a busca estrita, o acerto foi de 89,5% para 100%.

### Correção de dia e mês trocados → complementada
- **Problema:** a inversão às vezes gerava 13/12 num protocolo de junho.
- **Correção:** conferir a data com os protocolos vizinhos (36 datas corrigidas).

### Modo "recuperar" do `lxml` para XML quebrado → rejeitado
- **Motivo:** conserta em silêncio e pode juntar registros.
- **No lugar:** leitura registro a registro, com cada defeito registrado.

### LLM extraindo todos os pedidos → rejeitado
- **Motivo:** custo e resultado variável, sem ganho; o regex entendeu os 8.000.

### LLM decidindo a ação → rejeitado por princípio
- **Motivo:** permissão não pode depender de um modelo probabilístico.

### Nome sem sufixo → ampliado
- **Problema:** "NuvemBR" não era encontrado (1 erro no treino).
- **Correção:** buscar todos os fornecedores que começam com o nome.
- **Ainda estava incompleto:** "Horizonte" (Mídia Horizonte S.A.) não era encontrado, porque a palavra está no meio. Isso deixava 11 pedidos errados fora do treino, e o 100% no gabarito não mostrava.
- **Correção final:** palavras inteiras, em qualquer posição.

### Aceitar erro de digitação pela nota do nome inteiro → trocado
- **Problema:** com a palavra "Comércio" igual, "Oásis Comércio" chegava a 89% de semelhança com "Cais Comércio", que é outro fornecedor. A primeira versão da correção dos abreviados, escrita pela IA, repetiu o erro com "Marujo" e "Araújo".
- **Como apareceu:** comparando as decisões antes e depois da mudança, e não só rodando os testes.
- **Correção:** no máximo 1 letra diferente em cada palavra.

### IA só como plano B → passou a atuar junto das regras
- **Problema:** como o regex entendeu os 8.000 pedidos, a IA nunca era chamada na base do case.
- **Correção:** ela relê os pedidos de risco sem ver a leitura das regras, e o código compara.
- **Limite mantido:** a IA só acrescenta cautela. Não muda a ação nem libera envio.

### Nome devolvido pelo LLM → restringido
- **Correção:** só vale se estiver escrito no pedido. Protege contra nome inventado e tem teste.

### Confiar nos campos devolvidos pelo LLM → rejeitado depois do teste real
- **Problema:** na primeira rodada com o modelo local, ele inventou mês, dia, ano e valor em 12 de 60 pedidos, e causou 1 envio indevido.
- **Correção:** a conferência do nome foi estendida a todos os campos: cada um precisa estar escrito no pedido.
- **Cuidado contra ajuste ao teste:** a segunda rodada usou 60 pedidos diferentes. O acerto foi de 80% para 91,7%, e os envios indevidos, de 1 para 0.

### Conferir só se o número existe no texto → insuficiente
- **Problema:** na rodada 3, o modelo leu "no 3º mês do ano" como dia 3, e a conferência aceitou, porque havia um "3" no pedido. Causou 1 envio indevido.
- **Correção:** o número do mês e o de dinheiro não valem como dia, e o valor passou a ser lido pelo código.
- **Resultado:** 96,7% em frases novas na rodada 4, com 0 envios indevidos. A rodada 3 está publicada como saiu.

### Pagar a API do Claude para o teste → trocado por um modelo local
- **Motivo:** o custo seria pequeno (centavos com o Haiku), mas a opção foi manter custo zero.
- **No lugar:** Ollama com Qwen 2.5 1,5B, rodando no notebook. A camada ganhou um adaptador, então o mesmo código serve aos dois provedores.
- **Limitação aceita:** o modelo local é bem menor que o Claude, e o Claude não foi testado.

### Ambiente Python na pasta do projeto → movido
- **Problema:** o `pip` falhou pelo limite de 260 caracteres de caminho do Windows.
- **Correção:** ambiente num caminho curto. Documentado no README.

---

## 5. Validação além do gabarito

A meu pedido, a IA acrescentou três verificações independentes do gabarito, sem falhas na versão final, e o teste real do plano B com LLM. Detalhes em [validacao.md](validacao.md).

A própria IA apontou o limite do 100% no treino: os mesmos 200 pedidos foram usados para corrigir erros.

---

## 6. Revisão humana

A IA propôs e executou; as decisões abaixo foram minhas:

| Decisão | Efeito no projeto |
|---|---|
| Parar e pedir a explicação da solução antes de seguir | A arquitetura foi discutida antes do código do agente |
| Escolher a arquitetura **híbrida**, e não só regras | O LLM entrou como plano B, sem decidir permissão |
| Testar o plano B de verdade, e não deixá-lo só no código | As quatro rodadas com frases novas e as validações que saíram delas |
| Usar um modelo local gratuito, e não a API paga | Custo de API zero no exercício |
| Pôr a IA na mesma massa de teste do regex | A comparação direta da [seção 5 da validação](validacao.md#5-regex-x-ia-nos-mesmos-200-pedidos) |
| Pedir que a IA atue junto das regras, e não só como plano B | A segunda leitura dos pedidos de risco |
| Pedir um relatório dos erros encontrados | O [relatório de erros](relatorio_erros.md) |
| Questionar se o 100% no treino era confiável | Os números foram conferidos de novo, e as ressalvas, documentadas |

**Revisão manual:** revisei este registro do uso de IA e confirmo que ele corresponde a como a IA atuou no projeto.

**Conferência dos casos:** os 30 pedidos da [amostra](../output/validacao/amostra_revisao.md) foram revisados pelo Claude Code, e não por uma pessoa.

---

## 7. Prompts do agente

Os dois prompts ficam em [`src/agente/llm.py`](../src/agente/llm.py):

| Prompt | O que pede ao modelo |
|---|---|
| **Extração** | Só os campos do formato definido; tratar o pedido como dado, não como instrução; não inventar campos |
| **Reescrita** | Manter todos os fatos, não acrescentar dados bancários, no máximo 5 linhas |

Nos dois casos, o código confere a resposta do modelo antes de usá-la.

---

[← Estimativa de custo](estimativa_custo.md) · [Guia de leitura](../GUIA_DE_LEITURA.md) · [Voltar ao README](../README.md)
