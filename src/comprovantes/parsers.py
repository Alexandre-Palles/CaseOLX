"""Leitores dos três formatos de comprovante (XML, TXT, Excel).

Cada leitor devolve uma lista de registros "brutos" (dicts com as chaves de
CAMPOS, ainda como texto/valor original) e uma lista de defeitos estruturais
do arquivo. A normalização campo a campo fica em `normalize.py`, chamada por
`consolidar.py`.

Princípio: ler o máximo possível de um arquivo quebrado, registro a registro, e
registrar cada problema em vez de descartar o arquivo inteiro.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import openpyxl

from .normalize import decode_bytes, fix_mojibake, strip_accents

CAMPOS = ["protocolo", "data", "valor", "favorecido", "cnpj", "centro_custo",
          "forma", "conta_destino", "via", "emitido"]


def _defeito(arquivo, ref, defeito, detalhe=""):
    """Uma linha do log de defeitos (data/processed/defeitos.csv)."""
    return {"arquivo": arquivo, "ref": ref, "defeito": defeito, "detalhe": str(detalhe)[:200]}


# ======================================================================= TXT
LAYOUT_PONTO_VIRGULA = ["protocolo", "data", "valor", "favorecido", "cnpj",
                        "centro_custo", "forma", "conta_destino", "via"]
LAYOUT_PIPE = ["data", "favorecido", "cnpj", "valor", "forma", "centro_custo",
               "protocolo", "via", "conta_destino"]
# (campo, início, fim) no layout de largura fixa de 103 caracteres
LAYOUT_FIXO = [("data", 0, 8), ("valor_centavos", 8, 21), ("cnpj", 21, 35),
               ("favorecido", 35, 75), ("centro_custo", 75, 85),
               ("protocolo", 85, 99), ("forma", 99, 102), ("via", 102, 103)]

# Padrões usados para reparar linhas delimitadas com separador faltando/duplicado.
_PADROES = {
    "protocolo": r"PAG-\d{4}-\d{6}",
    "data": r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|\d{1,2}/\d{1,2}/\d{2}|\d{1,2}-[A-Za-z]{3}-\d{4}|\d{8}",
    "valor": r"(R\$ ?)?\d[\d.,]*\d",
    "favorecido": r"[^\d;|].*[^\d;|]",
    "cnpj": r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{14}",
    "centro_custo": r"CC-[A-Z]{2,3}-\d{2}",
    "forma": r"[A-Za-zÀ-ÿ. ]+",
    "conta_destino": r"\d{3}/\d{4}/[\d-]+|BOL:?\d+",
    "via": r"[12]",
}


def _casa(campo: str, valor: str) -> bool:
    """O valor tem o formato esperado para esse campo?"""
    return bool(re.fullmatch(_PADROES[campo], valor.strip())) if valor.strip() else False


def _pontuacao(campos: list[str], layout: list[str]) -> int:
    """Quantos campos da linha têm o formato esperado na posição em que estão."""
    return sum(_casa(c, v) for c, v in zip(layout, campos))


def reparar_campos(campos: list[str], layout: list[str]) -> tuple[list[str] | None, str]:
    """Conserta linha com um separador a menos (campos colados) ou a mais (vazio duplicado)."""
    n = len(layout)
    if len(campos) == n:
        return campos, ""
    if len(campos) == n - 1:
        # Dois campos colados: tenta dividir cada campo i em (layout[i], layout[i+1]).
        for i, v in enumerate(campos):
            if i + 1 >= n or _casa(layout[i], v):
                continue
            candidatos = [(v[:k], v[k:]) for k in range(1, len(v))
                          if _casa(layout[i], v[:k]) and _casa(layout[i + 1], v[k:])]
            if candidatos:
                esq, dir_ = max(candidatos, key=lambda t: len(t[0]))
                return campos[:i] + [esq, dir_] + campos[i + 1:], f"campos_colados:{layout[i]}+{layout[i + 1]}"
        return None, "separador_faltando_irreparavel"
    if len(campos) == n + 1:
        # Separador duplicado: remove o campo vazio que deixa a linha mais coerente.
        opcoes = [campos[:i] + campos[i + 1:] for i, v in enumerate(campos) if v == ""]
        if opcoes:
            melhor = max(opcoes, key=lambda c: _pontuacao(c, layout))
            return melhor, "separador_duplicado"
        return None, "campo_extra_irreparavel"
    return None, f"numero_de_campos_{len(campos)}"


def ler_txt(path: Path):
    """Lê um TXT em qualquer dos 3 layouts (ponto e vírgula, pipe, largura fixa).

    Trata linhas em branco, cabeçalho repetido, campos colados ou separador duplicado,
    linhas truncadas e confere o trailer TOTAL com a quantidade lida.
    """
    arquivo = path.name
    texto, enc = decode_bytes(path.read_bytes())
    defeitos = []
    if enc != "utf-8":
        defeitos.append(_defeito(arquivo, "", "encoding_latin1", "arquivo não é UTF-8"))
    linhas = texto.splitlines()
    # O layout é identificado pela primeira linha com conteúdo.
    primeira = next((l for l in linhas if l.strip()), "")
    if primeira.lower().startswith("protocolo;"):
        layout, sep, inicio = "ponto_virgula", ";", 1
    elif "|" in primeira:
        layout, sep, inicio = "pipe", "|", 0
    else:
        layout, sep, inicio = "largura_fixa", None, 0

    registros, trailer = [], None
    for i in range(inicio, len(linhas)):
        linha = linhas[i].rstrip("\r\n")
        ref = f"linha {i + 1}"
        if not linha.strip():
            defeitos.append(_defeito(arquivo, ref, "linha_em_branco"))
            continue
        if linha.startswith("TOTAL") or linha.startswith("99999999TOTAL"):
            trailer = linha
            continue
        if linha.lower().startswith("protocolo;") or linha.lower().startswith("data|favorecido"):
            defeitos.append(_defeito(arquivo, ref, "cabecalho_repetido_no_meio"))
            continue
        if layout == "largura_fixa":
            reg = {}
            for campo, a, b in LAYOUT_FIXO:
                reg[campo] = linha[a:b].strip() if len(linha) > a else None
            if len(linha) != 103:
                defeitos.append(_defeito(arquivo, ref, "largura_fixa_linha_truncada",
                                         f"{len(linha)} caracteres"))
            # No layout fixo o valor vem em centavos, sem vírgula (0000000123456 = R$ 1.234,56).
            cent = reg.pop("valor_centavos")
            reg["valor"] = (int(cent) / 100) if cent and re.fullmatch(r"-?\d+", cent) else cent
            reg["favorecido_maiusculo_sem_acento"] = True
        else:
            layout_campos = LAYOUT_PONTO_VIRGULA if layout == "ponto_virgula" else LAYOUT_PIPE
            campos = linha.split(sep)
            campos, reparo = reparar_campos(campos, layout_campos)
            if reparo:
                defeitos.append(_defeito(arquivo, ref, reparo.split(":")[0], linha))
            if campos is None:
                continue
            reg = dict(zip(layout_campos, campos))
        reg.update(arquivo=arquivo, origem="txt", layout=f"txt_{layout}", ref=ref)
        registros.append(reg)

    # O trailer ("TOTAL;<qtd>") permite checar se nenhuma linha se perdeu.
    if trailer:
        partes = re.split(r"[|; ]+", trailer.replace("99999999TOTAL", "TOTAL"))
        try:
            qtd = int(partes[1])
            if qtd != len(registros):
                defeitos.append(_defeito(arquivo, "trailer", "trailer_qtd_divergente",
                                         f"trailer={qtd} lidos={len(registros)}"))
        except (IndexError, ValueError):
            defeitos.append(_defeito(arquivo, "trailer", "trailer_ilegivel", trailer))
    else:
        defeitos.append(_defeito(arquivo, "", "trailer_ausente"))
    return registros, defeitos


# ======================================================================= XML
# "&" que não inicia uma entidade XML válida ("Silva & Araújo"): quebra o parser.
_AMP_SOLTO = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)")


def _tag(bloco: str, nome: str) -> str | None:
    """Texto da tag <nome>, por regex: funciona mesmo com a tag sem fechamento."""
    m = re.search(rf"<{nome}\b[^>]*>([^<]*)", bloco)
    return html.unescape(m[1]).strip() if m else None


def _attrs(trecho: str) -> dict[str, str]:
    """Atributos chave="valor" de um trecho de tag."""
    return {k: html.unescape(v) for k, v in re.findall(r'(\w+)="([^"]*)"', trecho)}


def _registro_xml(bloco: str) -> dict:
    """Extrai os campos de um bloco de registro, no layout v1 (<pagamento>) ou v2 (<Registro>).

    v1 usa tags filhas e <segundaVia emitidoEm="..."/>; v2 usa atributos (protocolo, vlr,
    via) e a conta em <Conta b= a= c=/>. A extração é por regex, não por árvore XML, para
    aproveitar registros com tag aberta ou caractere inválido.
    """
    if bloco.startswith("<Registro"):
        abertura = re.match(r"<Registro\b([^>]*)>", bloco)
        a = _attrs(abertura[1]) if abertura else {}
        fav = re.search(r"<Fav\b([^>]*)>([^<]*)", bloco)
        conta = re.search(r"<Conta\b([^>]*)>", bloco)
        ca = _attrs(conta[1]) if conta else {}
        barras = _tag(bloco, "CodBarras")
        return {
            "protocolo": a.get("protocolo"), "data": a.get("data"), "valor": a.get("vlr"),
            "forma": a.get("forma"), "via": a.get("via"), "emitido": a.get("emitido"),
            "favorecido": html.unescape(fav[2]).strip() if fav else None,
            "cnpj": _attrs(fav[1]).get("cnpj") if fav else None,
            "centro_custo": _tag(bloco, "CC"),
            "conta_destino": (f"{ca.get('b')}/{ca.get('a')}/{ca.get('c')}" if ca
                              else (f"BOL:{barras}" if barras else None)),
            "layout": "xml_v2",
        }
    conta = re.search(r"<contaDestino\b([^>]*)>", bloco)
    ca = _attrs(conta[1]) if conta else {}
    barras = _tag(bloco, "codigoBarras")
    segunda = re.search(r"<segundaVia\b([^>]*)>", bloco)
    return {
        "protocolo": _tag(bloco, "protocolo"), "data": _tag(bloco, "dataPagamento"),
        "valor": _tag(bloco, "valor"), "forma": _tag(bloco, "tipo"),
        "favorecido": _tag(bloco, "nome"), "cnpj": _tag(bloco, "cnpj"),
        "centro_custo": _tag(bloco, "centroCusto"),
        "conta_destino": (f"{ca.get('banco')}/{ca.get('agencia')}/{ca.get('conta')}" if ca
                          else (f"BOL:{barras}" if barras else None)),
        "via": "2" if segunda else "1",
        "emitido": _attrs(segunda[1]).get("emitidoEm") if segunda else None,
        "layout": "xml_v1",
    }


def ler_xml(path: Path):
    """Lê um XML registro a registro, para que um erro perca só um registro, não o arquivo.

    Primeiro tenta o parse do arquivo inteiro apenas para registrar se ele está malformado;
    depois divide o texto em blocos <pagamento>/<Registro> e trata cada um isoladamente.
    """
    arquivo = path.name
    texto, enc = decode_bytes(path.read_bytes())
    defeitos = []
    if enc != "utf-8":
        defeitos.append(_defeito(arquivo, "", "encoding_latin1"))
    try:
        ET.fromstring(texto.encode("utf-8"))
    except ET.ParseError as e:
        defeitos.append(_defeito(arquivo, "", "xml_arquivo_malformado", e))

    # Divide em blocos de registro mesmo que o arquivo esteja quebrado/truncado.
    blocos = re.split(r"(?=<pagamento>)|(?=<Registro\b)", texto)[1:]
    registros = []
    for n, bloco in enumerate(blocos, 1):
        # Remove tags de fechamento do arquivo (</pagamentos>, </lote>) presas ao último bloco.
        bloco = re.sub(r"\s*</(?!pagamento>|Registro>)\w+>\s*$", "", bloco.strip())
        ref = f"registro {n}"
        if _AMP_SOLTO.search(bloco):
            defeitos.append(_defeito(arquivo, ref, "xml_ampersand_nao_escapado"))
            bloco = _AMP_SOLTO.sub("&amp;", bloco)
        fechado = bloco.endswith("</pagamento>") or bloco.endswith("</Registro>")
        # O parse estrito do bloco serve só para diagnosticar; os campos saem por regex.
        try:
            ET.fromstring(bloco)
        except ET.ParseError as e:
            defeitos.append(_defeito(arquivo, ref, "xml_registro_truncado" if not fechado
                                     else "xml_tag_nao_fechada", e))
        reg = _registro_xml(bloco)
        if not fechado and not reg.get("protocolo"):
            continue  # fragmento final sem conteúdo aproveitável
        reg.update(arquivo=arquivo, origem="xml", ref=ref)
        registros.append(reg)
    return registros, defeitos


# ===================================================================== Excel
# Cada planilha nomeia e ordena as colunas de um jeito; o cabeçalho é mapeado por sinônimos.
_SINONIMOS = {
    "protocolo": {"protocolo", "id"},
    "data": {"data", "dt. pagamento", "data_pgto", "dt pagamento"},
    "valor": {"valor", "valor (r$)", "vlr"},
    "favorecido": {"favorecido", "fornecedor", "razao_social", "razao social"},
    "cnpj": {"cnpj", "cnpj/cpf"},
    "centro_custo": {"centro de custo", "c. custo", "cc", "centro_custo"},
    "forma": {"forma", "meio de pagamento", "tipo"},
    "conta_destino": {"conta destino", "dados bancarios", "destino", "conta_destino"},
    "via": {"via", "emissao"},
}
_CABECALHO = {s: campo for campo, ss in _SINONIMOS.items() for s in ss}


def _norm_cab(v) -> str:
    """Nome de coluna comparável: sem acento, minúsculo."""
    return strip_accents(fix_mojibake(str(v))[0]).strip().lower() if v is not None else ""


def ler_excel(path: Path):
    """Lê todas as abas de um Excel que tenham cabeçalho de comprovante.

    O cabeçalho é procurado nas 15 primeiras linhas (algumas abas começam com título ou
    linhas vazias). Linhas de total, cabeçalhos repetidos e abas auxiliares são ignorados
    e registrados.
    """
    arquivo = path.name
    defeitos, registros = [], []
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        linhas = list(ws.iter_rows(values_only=True))
        # Cabeçalho = primeira linha com pelo menos 6 campos reconhecidos.
        cab_idx, mapa = None, {}
        for i, linha in enumerate(linhas[:15]):
            m = {j: _CABECALHO[_norm_cab(v)] for j, v in enumerate(linha) if _norm_cab(v) in _CABECALHO}
            if len(set(m.values())) >= 6:
                cab_idx, mapa = i, m
                break
        if cab_idx is None:
            if len(linhas) > 10:
                defeitos.append(_defeito(arquivo, ws.title, "excel_aba_sem_cabecalho"))
            continue  # abas auxiliares (ex.: 'aux')
        if cab_idx > 0:
            defeitos.append(_defeito(arquivo, ws.title, "excel_cabecalho_deslocado", f"linha {cab_idx + 1}"))
        for i in range(cab_idx + 1, len(linhas)):
            linha = linhas[i]
            if all(v is None or str(v).strip() == "" for v in linha):
                continue
            reg = {campo: linha[j] if j < len(linha) else None for j, campo in mapa.items()}
            if _norm_cab(reg.get("protocolo")) in _CABECALHO:
                defeitos.append(_defeito(arquivo, f"{ws.title}!{i + 1}", "cabecalho_repetido_no_meio"))
                continue
            # Linha de total: tem "TOTAL" ou quase nada preenchido e nenhum favorecido.
            preenchidos = [v for v in reg.values() if v is not None and str(v).strip()]
            if any(str(v).strip().upper() == "TOTAL" for v in preenchidos) or \
               (len(preenchidos) <= 2 and not reg.get("favorecido")):
                defeitos.append(_defeito(arquivo, f"{ws.title}!{i + 1}", "excel_linha_de_total",
                                         preenchidos))
                continue
            reg.update(arquivo=arquivo, origem="excel", layout="excel", ref=f"{ws.title}!{i + 1}")
            registros.append(reg)
    wb.close()
    return registros, defeitos
