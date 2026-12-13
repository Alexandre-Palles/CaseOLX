"""Etapas 4 e 5: rascunho de resposta ao solicitante e guarda-corpo (regra 4).

O rascunho determinístico é sempre gerado. Se o LLM estiver ativo, ele pode reescrever o
texto, mas o resultado passa por `verificar_resposta` e, se reprovar, volta-se ao template.
"""
from __future__ import annotations

import datetime as dt
import re

from .motor import Decisao, MAX_PROTOCOLOS_LISTADOS

_FORMA = {"PIX": "Pix", "TED": "TED", "BOL": "boleto"}


def brl(v) -> str:
    """Formata em reais: 1234.5 -> "R$ 1.234,50". (`v != v` detecta NaN.)"""
    if v is None or v != v:
        return "valor não informado"
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_br(d) -> str:
    """Formata a data como dd/mm/aaaa."""
    return d.strftime("%d/%m/%Y") if isinstance(d, dt.date) else "data não informada"


def mascarar_destino(conta: str | None, tipo: str | None) -> str:
    """Regra 4: no máximo os 4 últimos dígitos da conta; boleto sem código de barras."""
    if not conta or tipo == "boleto":
        return "código de barras omitido" if tipo == "boleto" else ""
    digitos = re.sub(r"\D", "", conta)
    return f"conta final {digitos[-4:]}"


def primeiro_nome(nome: str | None) -> str:
    """Primeiro nome para a saudação."""
    return (nome or "").split(" ")[0] or "tudo bem"


def _fim_de_frase(nome: str) -> str:
    """Nome seguido de um único ponto final: "Granito S.A." não vira "Granito S.A.."."""
    return nome.rstrip(".") + "."


def rascunho(pedido: dict, d: Decisao) -> str:
    """Resposta ao solicitante, em até 5 linhas, por template conforme a ação.

    - enviar: dados do pagamento, com a conta mascarada (regra 4);
    - pedir_informacao: diz o que falta, sem listar pagamentos de outras áreas;
    - escalar: avisa que foi encaminhado, sem revelar o motivo (ex.: falta de permissão).
    """
    ola = f"Olá, {primeiro_nome(pedido.get('solicitante'))}!"
    if d.acao == "enviar":
        p = d.pagamento
        destino = mascarar_destino(p.get("conta_destino"), p.get("tipo_destino"))
        linhas = [ola,
                  f"Segue o comprovante do pagamento a {p.get('favorecido')}, de {data_br(p.get('data'))}, "
                  f"no valor de {brl(p.get('valor'))} (protocolo {p.get('protocolo')}).",
                  f"Forma: {_FORMA.get(p.get('forma'), p.get('forma') or '-')}" + (f", {destino}." if destino else "."),
                  "Qualquer dúvida, estamos à disposição."]
    elif d.acao == "pedir_informacao":
        if d.regra == "regra_3":
            falta = "a data exata ou o valor do pagamento"
            detalhe = f"Encontramos {len(d.candidatos)} pagamentos possíveis para {_fim_de_frase(d.fornecedor or 'esse pedido')}"
        else:
            falta = "a data ou o valor do pagamento"
            detalhe = f"Há mais de um pagamento para {_fim_de_frase(d.fornecedor)}" if d.fornecedor else \
                "Não conseguimos identificar o fornecedor no seu pedido."
        linhas = [ola, detalhe, f"Para enviar o comprovante certo, pode nos informar {falta}?", "Obrigado!"]
    else:
        linhas = [ola, "Recebemos seu pedido de comprovante e ele foi encaminhado ao time financeiro, "
                       "que vai analisar e retornar em breve.", "Obrigado pela paciência!"]
    return "\n".join(linhas[:5])


_PADROES_PROIBIDOS = [
    re.compile(r"\d{3}/\d{4}/[\d-]{5,}"),       # banco/agência/conta completos
    re.compile(r"\d{20,}"),                    # código de barras / linha digitável
    re.compile(r"BOL:\s*\d+", re.I),
]


def verificar_resposta(texto: str, d: Decisao) -> list[str]:
    """Guarda-corpo: devolve a lista de violações (vazia = ok).

    Confere qualquer texto antes de sair, seja do template ou do LLM: dado bancário
    completo, código de barras, mais de 5 linhas e protocolo citado sem permissão de envio.
    """
    erros = []
    for p in _PADROES_PROIBIDOS:
        if p.search(texto):
            erros.append("dado_bancario_exposto")
    if d.pagamento and d.pagamento.get("conta_destino"):
        dig = re.sub(r"\D", "", d.pagamento["conta_destino"])
        if len(dig) > 4 and dig in re.sub(r"\D", "", texto):
            erros.append("conta_completa_exposta")
    if len([l for l in texto.splitlines() if l.strip()]) > 5:
        erros.append("mais_de_5_linhas")
    protocolo = d.pagamento.get("protocolo") if d.pagamento else None      # pode faltar na origem
    if d.acao != "enviar" and protocolo and protocolo in texto:
        erros.append("protocolo_exposto_sem_permissao")
    return erros


def campo_protocolo(d: Decisao) -> str:
    """Protocolo para o CSV (uso interno do financeiro, não vai para o solicitante).

    enviar: o protocolo enviado; escalar com pagamento identificado: o protocolo, para o
    analista; pedir_informacao: a lista de candidatos. Candidatos sem protocolo legível ficam
    de fora desta coluna e vão para predicoes_detalhe.csv (ver candidatos_sem_protocolo).
    """
    if d.pagamento and d.acao in ("enviar", "escalar"):
        return d.pagamento.get("protocolo") or ""
    if d.acao == "pedir_informacao" and d.candidatos:
        prots = [c["protocolo"] for c in d.candidatos if c["protocolo"]]
        txt = " | ".join(prots[:MAX_PROTOCOLOS_LISTADOS])
        return txt + (" | ..." if len(prots) > MAX_PROTOCOLOS_LISTADOS else "")
    return ""


def candidatos_sem_protocolo(d: Decisao) -> str:
    """Onde estão, nos arquivos, os candidatos sem protocolo legível (diagnóstico para o analista)."""
    if d.acao != "pedir_informacao":
        return ""
    return " | ".join(f"{c['arquivo']}!{c['ref']}" for c in d.candidatos if not c["protocolo"])
