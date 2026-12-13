"""Etapa 1 do agente: extrair do texto livre o que identifica o pagamento.

Determinística (regex). Devolve um dict com:
  fornecedor_texto  nome como escrito no pedido (ou None)
  folha             True se o pedido é da folha de pagamento
  data              data exata (date) ou None
  mes               mês (1-12) quando só o mês é citado
  valor             valor citado (float) ou None
  valor_tolerancia  0.01 para valor exato; maior para "uns R$ 15,4 mil"
  extraido_por      'regex' (ou 'llm' quando o plano B preencher)
"""
from __future__ import annotations

import datetime as dt
import re

MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5,
         "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10,
         "novembro": 11, "dezembro": 12}
_MES_RE = "|".join(MESES)
ANO = 2026

# Padrões de onde o nome do fornecedor aparece. O nome é capturado de forma "preguiçosa"
# até o terminador típico de cada modelo de frase.
_PADROES_NOME = [
    r"pagamento de .+? para a (?P<n>.+?), feito em",
    r"para a (?P<n>.+?)\? Foi em",
    r"\bpra (?P<n>.+?)\?",
    r"comprovante da (?P<n>.+?) \(",
    r"comprovante da (?P<n>.+?) referente a",
    r"comprovante da (?P<n>.+?) paga em",
    r"pagamento da (?P<n>.+?) que saiu",
    rf"pagamento da (?P<n>.+?),? de (?:{_MES_RE}|\d)",
    r"fornecedor (?P<n>.+?), é urgente",
    r"comprovante do (?:pix|ted|boleto) para (?P<n>.+?) do \d",
    r"comprovante da (?P<n>.+?)\?",
    r"pagamento de .+? para a (?P<n>.+?)\.\s*$",
    r"pagamento (?:da|para a) (?P<n>.+?)[?.]\s*$",
]


def corpo_do_pedido(pedido: dict) -> str:
    """Texto útil: no e-mail, remove saudação e assinatura."""
    texto = pedido["texto"]
    if pedido.get("canal") == "email":
        linhas = [l.strip() for l in texto.splitlines() if l.strip()]
        linhas = [l for l in linhas if not re.match(r"^(olá|ola|oi)[, ]+time financeiro", l, re.I)]
        if len(linhas) >= 3 and re.match(r"^(obrigad[oa]|att|abs|valeu)", linhas[-3], re.I):
            linhas = linhas[:-3]
        texto = " ".join(linhas)
    return re.sub(r"\s+", " ", texto).strip()


def _br_float(s: str) -> float:
    """Converte valor no formato brasileiro: 1.234,56 -> 1234.56."""
    return float(s.replace(".", "").replace(",", "."))


def extrair(pedido: dict) -> dict:
    """Extrai fornecedor, folha, data ou mês e valor do texto do pedido (ver o docstring do módulo).

    Quando o regex não entende o pedido (ver precisa_llm), executar.py pode acionar o LLM como plano B (--llm).
    """
    t = corpo_do_pedido(pedido)
    out = {"texto_util": t, "fornecedor_texto": None, "folha": bool(re.search(r"\bfolha\b", t, re.I)),
           "data": None, "mes": None, "valor": None, "valor_tolerancia": None,
           "relativa": None, "extraido_por": "regex"}

    # ---------------- valor
    # "uns R$ 15,4 mil" é aproximado: a tolerância é meia unidade da última casa citada.
    # Senão, um valor com centavos ("8.703,09") é exato, com tolerância de 1 centavo.
    if m := re.search(r"(?:uns|cerca de|aprox\w*)\s*(?:R\$\s*)?(\d+(?:,\d+)?)\s*mil", t, re.I):
        casas = len(m[1].split(",")[1]) if "," in m[1] else 0
        out["valor"] = _br_float(m[1]) * 1000
        out["valor_tolerancia"] = 0.5 * 10 ** (3 - casas) + 0.01   # 15,4 mil -> ±50
    elif m := re.search(r"(?<![\d/])(\d{1,3}(?:\.\d{3})*,\d{2})(?!\d)", t):
        out["valor"] = _br_float(m[1])
        out["valor_tolerancia"] = 0.01

    # ---------------- data
    # Do mais específico ao mais vago: data completa, só o mês, ou "ontem" (relativo ao recebimento).
    if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        out["data"] = _data(int(m[1]), int(m[2]), int(m[3]))
    elif m := re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t):
        out["data"] = _data(int(m[3]), int(m[2]), int(m[1]))
    elif m := re.search(r"\b(\d{1,2})/(2026|26)\b", t):              # folha "de 10/2026"
        out["mes"] = int(m[1])
    elif m := re.search(r"\b(\d{1,2})/(\d{1,2})\b", t):
        out["data"] = _data(ANO, int(m[2]), int(m[1]))
    elif m := re.search(rf"\b(\d{{1,2}}) de ({_MES_RE})\b", t, re.I):
        out["data"] = _data(ANO, MESES[m[2].lower()], int(m[1]))
    elif m := re.search(rf"\b({_MES_RE})\b", t, re.I):
        out["mes"] = MESES[m[1].lower()]
    if re.search(r"\bontem\b", t, re.I) and pedido.get("recebido_em"):
        out["data"] = pedido["recebido_em"].date() - dt.timedelta(days=1)
        out["relativa"] = "ontem"

    # ---------------- fornecedor
    # O primeiro padrão de frase que casar define o nome; a resolução contra o cadastro
    # (exato, abreviado ou com erro de grafia) fica em motor.Base.resolver_fornecedor.
    if not out["folha"]:
        for p in _PADROES_NOME:
            if m := re.search(p, t, re.I):
                nome = m["n"].strip(" ,.")
                if nome.endswith("S.A"):
                    nome += "."
                out["fornecedor_texto"] = nome
                break
    return out


def precisa_llm(ext: dict) -> bool:
    """Quando acionar o plano B (LLM): o regex não entendeu o pedido.

    1. Não achou o fornecedor nem a palavra "folha": sem isso, o pedido nem pode ser buscado.
    2. Achou o fornecedor, mas nenhuma data, mês ou valor, e o texto tem números:
       provavelmente há uma data ou valor escrito num formato que o regex não conhece
       ("22.07", "2602 reais e 91 centavos").
    """
    if not ext["folha"] and not ext["fornecedor_texto"]:
        return True
    sem_campos = not (ext["data"] or ext["mes"] or ext["valor"] is not None)
    resto = ext["texto_util"].replace(ext["fornecedor_texto"] or "", "")
    return sem_campos and bool(re.search(r"\d", resto))


def valor_nao_lido(ext: dict) -> bool:
    """O pedido cita um valor em dinheiro que ninguém conseguiu ler ("R$ 9000", sem os centavos)?

    Enviar sem conferir esse valor poderia entregar outro pagamento, então o motor escala o pedido.
    """
    return ext["valor"] is None and bool(re.search(r"R\$\s*\d|\d\s*(?:mil|reais)\b", ext["texto_util"], re.I))


def _data(y, m, d):
    """Data ou None se não existir."""
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None
