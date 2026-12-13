"""Etapas 2 e 3 do agente: buscar candidatos e decidir aplicando a política (6 regras).

A decisão é 100% determinística: os mesmos campos de entrada levam sempre à mesma ação, e nenhum
modelo de IA participa dela. A IA atua antes, se o plano B ler o pedido (llm.py), e depois, na
segunda leitura que ordena a revisão humana (conferencia.py). Cada decisão carrega a regra aplicada, uma confiança e os sinais de risco.
"""
from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict
from dataclasses import dataclass, field

import pandas as pd
from rapidfuzz import fuzz, process
from rapidfuzz.distance import OSA

from src.comprovantes.cadastro import Cadastro
from src.comprovantes.normalize import nome_chave
from .extracao import valor_nao_lido

CC_FOLHA = "CC-RH-02"                 # centro de custo da folha de pagamento (regra 1)
AREAS_FOLHA = {"rh", "financas"}      # únicas áreas que podem receber a folha
SUFIXOS = ("LTDA", "ME", "EPP", "S A")
LIGACOES = {"&", "E", "DE", "DA", "DO", "DAS", "DOS"}   # ignoradas ao comparar nomes abreviados
# Nota mínima (0-100) do nome inteiro para ser candidato a erro de grafia ("Vaguarda" -> "Vanguarda").
# É só o primeiro filtro: depois, cada palavra pode diferir em no máximo 1 letra (_so_erro_de_digitacao).
LIMIAR_FUZZY = 88
MAX_PROTOCOLOS_LISTADOS = 6           # protocolos citados na coluna do CSV em "pedir_informacao"


@dataclass
class Decisao:
    """Resultado do motor para um pedido: a ação, por qual regra e com que evidências."""
    acao: str                      # enviar | pedir_informacao | escalar
    regra: str                     # regra da política que decidiu
    motivo: str                    # justificativa legível
    pagamento: dict | None = None  # registro escolhido (quando enviar)
    candidatos: list[dict] = field(default_factory=list)
    confianca: float = 1.0
    sinais: list[str] = field(default_factory=list)
    fornecedor: str | None = None


def _palavras(chave: str) -> list[str]:
    """Palavras que identificam o nome, sem as ligações ("Almeida & Prado" = "Almeida e Prado")."""
    return [w for w in chave.split() if w not in LIGACOES]


def _palavra_bate(curta: str, inteira: str) -> bool:
    """Mesma palavra, ou abreviada com ponto ("SERV." bate com "SERVICOS").

    Sem o ponto, só vale a palavra inteira: "Faro" não é "Faróis".
    """
    if curta.endswith("."):
        return len(curta) >= 4 and inteira.startswith(curta[:-1])
    return curta == inteira


def nome_abreviado_de(nome: str, chave: str) -> bool:
    """O nome escrito no pedido é uma forma curta desta razão social?

    Vale quando todas as palavras do pedido aparecem na razão social, na mesma ordem, em qualquer
    posição: no começo ("NuvemBR"), no meio ("Horizonte" em "Mídia Horizonte S.A.") ou puladas
    ("Fontes Materiais" em "Fontes & Souza Materiais Ltda").
    """
    pedidas = _palavras(nome_chave(re.sub(r"(?<=\w{3})\.", " PONTOFINAL ", nome)))
    curtas: list[str] = []
    for w in pedidas:
        if w == "PONTOFINAL":
            curtas[-1] += "."
        else:
            curtas.append(w)
    restantes = iter(_palavras(chave))
    return bool(curtas) and all(any(_palavra_bate(c, w) for w in restantes) for c in curtas)


def _so_erro_de_digitacao(pedido: list[str], oficial: list[str]) -> bool:
    """Os nomes diferem no máximo por 1 letra em cada palavra (trocada, a mais, a menos ou invertida)?

    Conferir palavra por palavra é essencial. A nota do nome inteiro esconde a diferença quando a outra
    palavra é comum: "Oásis Comércio" tem 89% de semelhança com "Cais Comércio", que é outro fornecedor.
    """
    return len(pedido) == len(oficial) and all(OSA.distance(a, b) <= 1 for a, b in zip(pedido, oficial))


def _trecho_parecido(k: str, chave: str) -> bool:
    """O nome pedido é um trecho da razão social com erro de digitação ("Horizomte")?

    Só para nomes com 6 letras ou mais: em nome curto, 1 letra já é outro nome ("Faro", "Farol").
    """
    ped, alvo = _palavras(k), _palavras(chave)
    return bool(ped) and len("".join(ped)) >= 6 and any(
        _so_erro_de_digitacao(ped, alvo[i:i + len(ped)]) for i in range(len(alvo) - len(ped) + 1))


class Base:
    """Índices sobre a tabela canônica de pagamentos."""

    def __init__(self, pagamentos: pd.DataFrame, cad: Cadastro, sem_protocolo: pd.DataFrame | None = None):
        """`sem_protocolo`: registros cujo protocolo não pôde ser lido nem recuperado. Entram na
        busca porque um pagamento real pode estar ali; mas nunca são enviados automaticamente."""
        self.cad = cad
        if sem_protocolo is not None and len(sem_protocolo):
            pagamentos = pd.concat([pagamentos, sem_protocolo.assign(n_registros="1")], ignore_index=True)
        df = pagamentos.copy().astype(object)
        df = df.where(df.notna(), None)          # NaN -> None nos campos de texto
        df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
        df["data"] = pd.to_datetime(df["data"], errors="coerce").dt.date
        df["via"] = pd.to_numeric(df["via"], errors="coerce").fillna(1).astype(int)
        self.df = df
        self.por_chave: dict[str, list[int]] = defaultdict(list)
        for i, k in zip(df.index, df["favorecido_chave"].fillna("")):
            if k:
                self.por_chave[k].append(i)
        # Nomes conhecidos = cadastro + o que aparece nos comprovantes.
        self.chaves = sorted(set(self.por_chave) | set(cad.forn_por_chave))
        self.folha = df[df["centro_custo"] == CC_FOLHA]

    # ------------------------------------------------------------- fornecedor
    def resolver_fornecedor(self, nome: str) -> tuple[list[str], float, list[str]]:
        """Encontra o fornecedor do pedido em 4 níveis: exato, abreviado, com erro de grafia, ou os dois.

        Devolve (chaves de fornecedor compatíveis, confiança, sinais). Lista vazia: o fornecedor não existe.
        """
        k = nome_chave(nome)
        completo = any(f" {k}".endswith(f" {s}") for s in SUFIXOS)
        # 1. Nome exato (após normalizar acentos, maiúsculas e pontuação). Alguns comprovantes vieram
        #    sem o "Ltda" ou "ME"; se esse nome não está no cadastro, ele é tratado como abreviado,
        #    para a busca também enxergar o fornecedor completo.
        if k in self.cad.forn_por_chave or (completo and k in self.por_chave):
            return [k], 1.0, []
        if not completo:
            # 2. Nome abreviado: TODOS os fornecedores que podem ser chamados assim. Podem ser vários
            #    ("X Ltda" e "X ME" são fornecedores diferentes), e aí a data e o valor desempatam; se
            #    continuar ambíguo, o agente pergunta. Com o sufixo ("X Ltda") o nome está completo:
            #    se não existe, não se aproxima (regra 5).
            abreviados = [c for c in self.chaves if nome_abreviado_de(nome, c)]
            if abreviados:
                return abreviados, 0.8, ["nome_incompleto"]
        # 3. Erro de grafia: até 1 letra por palavra. Fica com todos os nomes a até 2 pontos do melhor,
        #    e o filtro de data/valor desempata; se continuar ambíguo, o agente pergunta.
        achados = [a for a in process.extract(k, self.chaves, scorer=fuzz.ratio, limit=5, score_cutoff=LIMIAR_FUZZY)
                   if _so_erro_de_digitacao(k.split(), a[0].split())]
        if not achados and not completo:
            # 4. Abreviado E com erro de grafia ("Horizomte"): compara com cada trecho da razão social.
            trechos = [c for c in self.chaves if _trecho_parecido(k, c)]
            if trechos:
                return trechos, 0.7, ["nome_incompleto", "nome_aproximado:trecho"]
        if not achados:
            return [], 1.0, []
        melhor = achados[0][1]
        proximos = [c for c, s, _ in achados if s >= melhor - 2]
        return proximos, round(melhor / 100, 2), [f"nome_aproximado:{melhor:.0f}"]

    def pagamentos_de(self, chaves: list[str]) -> pd.DataFrame:
        """Todos os pagamentos dos fornecedores indicados."""
        idx = [i for k in chaves for i in self.por_chave.get(k, [])]
        return self.df.loc[sorted(set(idx))]


def filtrar(cands: pd.DataFrame, ext: dict) -> tuple[pd.DataFrame, list[str]]:
    """Aplica data/mês/valor com correspondência estrita (regra 5: não aproximar).

    Um comprovante sem o campo pedido (ex.: valor ausente na origem) NÃO casa. Se nada casa
    mas existem comprovantes do fornecedor com esse campo faltando, o sinal
    'possivel_comprovante_incompleto' é registrado para o analista que receber o escalonamento.
    """
    sinais = []
    # `estrito` decide; `frouxo` (aceita campo ausente) serve só para gerar o sinal acima.
    estrito = pd.Series(True, index=cands.index)
    frouxo = pd.Series(True, index=cands.index)
    if ext["data"]:
        estrito &= cands["data"] == ext["data"]
        frouxo &= cands["data"].isna() | (cands["data"] == ext["data"])
    elif ext["mes"]:
        no_mes = cands["data"].map(lambda d: bool(d) and d.month == ext["mes"])
        estrito &= no_mes
        frouxo &= cands["data"].isna() | no_mes
    if ext["valor"] is not None:
        bate = (cands["valor"] - ext["valor"]).abs() <= ext["valor_tolerancia"]
        estrito &= bate.fillna(False)
        frouxo &= cands["valor"].isna() | bate.fillna(False)
    r = cands[estrito]
    if r.empty and frouxo.any():
        sinais.append("possivel_comprovante_incompleto")
    if ext["valor_tolerancia"] and ext["valor_tolerancia"] > 0.01:
        sinais.append("valor_aproximado")
    return r, sinais


def _area_dona(pag: dict, cad: Cadastro) -> str | None:
    """Área dona do centro de custo do pagamento, ou None se o centro de custo é desconhecido."""
    return cad.cc_area.get(pag.get("centro_custo") or "")


def _lista_protocolos(cands: pd.DataFrame) -> list[dict]:
    """Candidatos em ordem de protocolo (os sem protocolo por último)."""
    return cands.sort_values("protocolo", na_position="last").to_dict("records")


def _impede_envio(pag: dict, ext: dict) -> tuple[str, str] | None:
    """(motivo, sinal) se o único candidato não pode sair sem uma pessoa conferir; None se pode."""
    if not pag.get("protocolo"):
        return (f"Registro correspondente em {pag['arquivo']} ({pag['ref']}) está sem protocolo legível; "
                "conferência humana antes de enviar.", "sem_protocolo")
    if valor_nao_lido(ext):
        return "O pedido cita um valor que não pôde ser lido; conferência humana antes de enviar.", "valor_nao_lido"
    return None


def decidir(pedido: dict, ext: dict, base: Base, resolvido=None) -> Decisao:
    """Aplica a tabela de decisão da política, nesta ordem (a primeira que se aplica decide):

    0. Solicitante fora do cadastro -> escalar (não há como verificar permissão).
    1. Folha de pagamento -> regra 1 (só RH e Finanças).
    2. Fornecedor inexistente -> escalar (regra 5).
    3. Só o fornecedor, que tem vários pagamentos -> pedir data ou valor (regra 6).
    4. Nenhum candidato após os filtros -> escalar (regra 5).
    5. Mais de um candidato -> pedir informação (regra 3). Vem ANTES da permissão, para a
       pergunta não revelar a que área pertence o pagamento.
    6. Candidato sem protocolo, ou valor do pedido que não pôde ser lido -> escalar para conferência humana.
    7. Permissão: área do solicitante = área dona do centro de custo -> enviar (regra 2).

    `resolvido` reaproveita um resultado de resolver_fornecedor (só para acelerar os testes em massa).
    """
    cad = base.cad
    area = pedido.get("area")
    area_nome = pedido.get("area_nome") or area

    if not pedido.get("solicitante_cadastrado"):
        return Decisao("escalar", "cadastro", "Solicitante não está no cadastro; sem como verificar permissão.")

    # ---------------- Regra 1: folha de pagamento
    if ext["folha"]:
        cands, sinais = filtrar(base.folha, ext)
        if not (ext["data"] or ext["mes"] or ext["valor"] is not None):
            return Decisao("pedir_informacao", "regra_6", "Pedido de folha sem mês ou valor; perguntar a competência.",
                           candidatos=_lista_protocolos(base.folha))
        if len(cands) == 0:
            return Decisao("escalar", "regra_5", "Nenhuma folha corresponde ao mês/valor informado.")
        if len(cands) > 1:
            return Decisao("pedir_informacao", "regra_3", "Mais de uma folha possível; perguntar mês ou valor.",
                           candidatos=_lista_protocolos(cands))
        pag = cands.iloc[0].to_dict()
        if area not in AREAS_FOLHA:
            return Decisao("escalar", "regra_1", f"Folha: solicitante é de {area_nome}, não de RH ou Finanças.",
                           pagamento=pag, sinais=sinais)
        if impede := _impede_envio(pag, ext):
            return Decisao("escalar", "regra_5", impede[0], pagamento=pag, sinais=sinais + [impede[1]])
        return Decisao("enviar", "regra_1", "Folha: solicitante é de RH ou Finanças, áreas autorizadas.",
                       pagamento=pag, sinais=sinais, fornecedor=pag.get("favorecido"))

    # ---------------- Fornecedor
    nome = ext["fornecedor_texto"]
    if not nome:
        return Decisao("pedir_informacao", "regra_6", "Não foi possível identificar o fornecedor no pedido.")
    chaves, conf_nome, sinais = resolvido or base.resolver_fornecedor(nome)
    sinais = list(sinais)
    if not chaves:
        return Decisao("escalar", "regra_5", f"Fornecedor '{nome}' não encontrado nos comprovantes nem no cadastro.",
                       fornecedor=nome)
    todos = base.pagamentos_de(chaves)

    # ---------------- Regra 6: só o fornecedor
    if not (ext["data"] or ext["mes"] or ext["valor"] is not None):
        if len(todos) == 0:
            return Decisao("escalar", "regra_5", "Fornecedor sem nenhum comprovante nos arquivos.", fornecedor=nome)
        if len(todos) > 1:
            return Decisao("pedir_informacao", "regra_6",
                           "Pedido só cita o fornecedor, que tem vários pagamentos; perguntar data ou valor.",
                           fornecedor=nome, sinais=sinais)
        cands = todos
    else:
        cands, s2 = filtrar(todos, ext)
        sinais += s2

    # ---------------- Regra 5: nada corresponde
    if len(cands) == 0:
        return Decisao("escalar", "regra_5", "Nenhum comprovante correspondente nos arquivos; escalar para o financeiro.",
                       fornecedor=nome, sinais=sinais)

    # ---------------- Regra 3: pagamentos diferentes possíveis (vias já unificadas por protocolo)
    if len(cands) > 1:
        return Decisao("pedir_informacao", "regra_3",
                       f"{len(cands)} pagamentos diferentes possíveis do fornecedor; perguntar data ou valor.",
                       candidatos=_lista_protocolos(cands), fornecedor=nome, sinais=sinais)

    pag = cands.iloc[0].to_dict()
    if impede := _impede_envio(pag, ext):
        return Decisao("escalar", "regra_5", impede[0], pagamento=pag, sinais=sinais + [impede[1]], fornecedor=nome)
    # Confiança: parte da certeza do nome e perde 0,1 por sinal de risco no comprovante.
    # Não muda a ação; serve para priorizar a revisão humana dos envios.
    conf = conf_nome
    # Envio baseado em campos que o LLM extraiu vai para a revisão humana antes de sair.
    if ext.get("extraido_por") == "llm":
        sinais.append("extraido_por_llm")
    if pag.get("cc_origem") != "comprovante":
        sinais.append(f"cc_{pag.get('cc_origem')}")
    if "data_inferida_pela_sequencia" in str(pag.get("defeitos")):
        sinais.append("data_inferida")
    conf -= 0.1 * len([s for s in sinais if not s.startswith("nome_")])

    # ---------------- Regras 1 e 2: permissão
    dona = _area_dona(pag, cad)
    if pag.get("centro_custo") == CC_FOLHA and area not in AREAS_FOLHA:
        return Decisao("escalar", "regra_1", "Comprovante da folha; solicitante não é de RH ou Finanças.",
                       pagamento=pag, sinais=sinais, fornecedor=nome)
    if dona is None:
        return Decisao("escalar", "regra_2", "Centro de custo do pagamento desconhecido; não é possível verificar a permissão.",
                       pagamento=pag, sinais=sinais, fornecedor=nome)
    if dona != area:
        return Decisao("escalar", "regra_2",
                       f"Solicitante da área {area_nome}; o centro de custo {pag['centro_custo']} pertence a "
                       f"{cad.area_nome.get(dona, dona)}.", pagamento=pag, sinais=sinais, fornecedor=nome)

    motivo = "Pagamento único identificado; solicitante é da área dona do centro de custo."
    if int(pag.get("n_registros") or 1) > 1 and int(pag.get("via") or 1) == 2:
        motivo = "Há duas vias do mesmo pagamento; vale a mais recente (2ª via)."
    elif "nome_incompleto" in sinais:
        motivo = f"Pagamento identificado pelo nome abreviado do fornecedor ({pag.get('favorecido')}); área dona."
    elif any(s.startswith("nome_") for s in sinais) or "valor_aproximado" in sinais:
        motivo = "Pagamento identificado apesar de erro de grafia ou valor aproximado; área dona."
    return Decisao("enviar", "regra_2", motivo, pagamento=pag, sinais=sinais,
                   confianca=round(max(conf, 0.0), 2), fornecedor=nome)
