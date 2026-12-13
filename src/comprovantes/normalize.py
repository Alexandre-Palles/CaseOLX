"""Normalização de campos dos comprovantes.

Cada função recebe o valor bruto (str, número, datetime ou None) e devolve
(valor_normalizado, lista_de_defeitos). Os defeitos são códigos curtos que vão
para o log de qualidade de dados; o valor normalizado é None quando não há
como recuperá-lo com segurança.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

ANO_ESPERADO = 2026
_MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
          "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
_EXCEL_EPOCH = dt.date(1899, 12, 30)


# ---------------------------------------------------------------- texto
def fix_mojibake(s: str) -> tuple[str, bool]:
    """Corrige texto UTF-8 que foi lido como Latin-1 ("ManutenÃ§Ã£o")."""
    if "Ã" in s or "Â" in s:
        try:
            return s.encode("latin-1").decode("utf-8"), True
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return s, False


def decode_bytes(raw: bytes) -> tuple[str, str]:
    """Decodifica bytes de arquivo: UTF-8 (com ou sem BOM), senão Latin-1."""
    try:
        return raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("latin-1"), "latin-1"


def strip_accents(s: str) -> str:
    """Remove acentos ("Jurídico" -> "Juridico"), para comparar textos de origens diferentes."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def nome_chave(nome: str | None) -> str:
    """Chave de comparação de razão social: sem acento, maiúscula, espaços únicos."""
    if not nome:
        return ""
    s = strip_accents(str(nome)).upper()
    s = s.replace("&AMP;", "&")
    s = re.sub(r"[^A-Z0-9& ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def limpar_nome(nome) -> tuple[str | None, list[str]]:
    """Limpa a razão social como veio no arquivo: desfaz &amp;, corrige encoding e espaços.

    A troca pelo nome oficial do cadastro acontece depois, em consolidar.normalizar_registro.
    """
    if nome is None or str(nome).strip() == "":
        return None, ["favorecido_ausente"]
    s = str(nome).replace("&amp;", "&")
    s, fixed = fix_mojibake(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s, (["encoding_mojibake"] if fixed else [])


# ---------------------------------------------------------------- data
def _mk_date(y: int, m: int, d: int) -> dt.date | None:
    """Cria a data ou devolve None se ela não existe (ex.: 30/02, mês 13)."""
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def parse_data(v) -> tuple[dt.date | None, list[str]]:
    """Converte os 7 formatos de data encontrados na base para datetime.date.

    Formatos: 2026-07-02, 02/07/2026, 02/07/26, 08-jun-2026, 20260702, serial do Excel
    (46035) e datetime do openpyxl. Correções aplicadas, sempre sinalizadas:
    - dia e mês invertidos, quando a data original é impossível e a invertida é válida;
    - ano diferente de 2026 trocado por 2026 (todos os protocolos são PAG-2026-*).
    Data impossível vira None; a consolidação tenta recuperá-la depois.
    """
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, ["data_ausente"]
    defeitos: list[str] = []
    d: dt.date | None = None
    if isinstance(v, dt.datetime):
        d = v.date()
    elif isinstance(v, dt.date):
        d = v
    elif isinstance(v, (int, float)):
        n = int(v)
        if 30000 < n < 80000:                     # número serial do Excel
            d = _EXCEL_EPOCH + dt.timedelta(days=n)
            defeitos.append("data_serial_excel")
        elif 19000101 <= n <= 21001231:           # AAAAMMDD numérico
            d = _mk_date(n // 10000, n // 100 % 100, n % 100)
    else:
        s = str(v).strip()
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T].*)?", s)
        if m:
            d = _mk_date(int(m[1]), int(m[2]), int(m[3]))
            if d is None and (d := _mk_date(int(m[1]), int(m[3]), int(m[2]))):
                defeitos.append("data_dia_mes_invertidos")
        elif m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})", s):
            y = int(m[3]); y = y + 2000 if y < 100 else y
            d = _mk_date(y, int(m[2]), int(m[1]))
            if d is None and (d := _mk_date(y, int(m[1]), int(m[2]))):
                defeitos.append("data_dia_mes_invertidos")
        elif m := re.fullmatch(r"(\d{1,2})-([A-Za-zç]{3})-(\d{4})", s):
            mes = _MESES.get(strip_accents(m[2]).lower())
            d = _mk_date(int(m[3]), mes, int(m[1])) if mes else None
        elif m := re.fullmatch(r"(\d{4})(\d{2})(\d{2})", s):
            d = _mk_date(int(m[1]), int(m[2]), int(m[3]))
        elif re.fullmatch(r"\d{5}(\.0)?", s):
            return parse_data(int(float(s)))
    if d is None:
        return None, defeitos + ["data_invalida"]
    if d.year != ANO_ESPERADO:
        # Todos os protocolos são PAG-2026-*; ano diferente é erro de digitação.
        corrigida = _mk_date(ANO_ESPERADO, d.month, d.day)
        if corrigida:
            return corrigida, defeitos + ["data_ano_fora_de_2026"]
        return None, defeitos + ["data_invalida"]
    return d, defeitos


# ---------------------------------------------------------------- valor
def parse_valor(v) -> tuple[float | None, list[str]]:
    """Converte valores em reais ("R$ 26.713,30", "5073,90", "5941.69", número) para float.

    O separador decimal é o último entre vírgula e ponto. Valor negativo vira positivo
    (sinal trocado no export); valor zero vira None, porque não identifica pagamento.
    """
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, ["valor_ausente"]
    if isinstance(v, (int, float)):
        val = round(float(v), 2)
    else:
        s = str(v).replace("R$", "").replace("\xa0", "").replace(" ", "").strip()
        if s.count(",") and s.count("."):
            if s.rfind(",") > s.rfind("."):       # 1.234,56
                s = s.replace(".", "").replace(",", ".")
            else:                                 # 1,234.56
                s = s.replace(",", "")
        elif s.count(","):
            s = s.replace(",", ".")
        elif s.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", s):
            s = s.replace(".", "")                # 1.234 (milhar sem centavos)
        try:
            val = round(float(s), 2)
        except ValueError:
            return None, ["valor_invalido"]
    if val == 0:
        return None, ["valor_zero"]
    if val < 0:
        # Comprovante de pagamento não tem valor negativo: sinal trocado no export.
        return -val, ["valor_negativo"]
    return val, []


# ---------------------------------------------------------------- outros
def parse_forma(v) -> tuple[str | None, list[str]]:
    """Normaliza a forma de pagamento ("Transferência PIX", "Transf. TED", "Bol.") para PIX, TED ou BOL."""
    if v is None or str(v).strip() == "":
        return None, ["forma_ausente"]
    s = strip_accents(fix_mojibake(str(v))[0]).lower()
    if "pix" in s:
        return "PIX", []
    if "ted" in s:
        return "TED", []
    if "bol" in s:
        return "BOL", []
    return None, ["forma_invalida"]


def parse_cnpj(v) -> tuple[str | None, list[str]]:
    """Formata o CNPJ como 00.000.000/0000-00, trocando a letra O por zero.

    Sem 14 dígitos, devolve None: o CNPJ pode ser inferido pelo nome na consolidação.
    """
    if v is None or str(v).strip() == "":
        return None, ["cnpj_ausente"]
    s, defeitos = str(v).strip(), []
    if re.search(r"[Oo]", s):
        s, defeitos = re.sub(r"[Oo]", "0", s), ["cnpj_letra_O_no_lugar_de_zero"]
    dig = re.sub(r"\D", "", s)
    if len(dig) != 14:
        return None, defeitos + ["cnpj_invalido"]
    return f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:]}", defeitos


CC_RE = re.compile(r"CC-[A-Z]{2,3}-\d{2}")


def parse_cc(v, validos: set[str] | None = None) -> tuple[str | None, list[str]]:
    """Remonta o centro de custo no formato CC-XXX-NN ("CCJUR05", "JUR-05" -> "CC-JUR-05").

    Com `validos`, um centro de custo fora do cadastro (ex.: CC-RH-99) vira None: não dá
    para confiar nele para checar permissão, e a regra 2 usa então o padrão do fornecedor.
    """
    if v is None or str(v).strip() == "":
        return None, ["cc_ausente"]
    s, defeitos = str(v).strip().upper(), []
    if not CC_RE.fullmatch(s):
        m = re.fullmatch(r"(?:CC)?[-_ ]?([A-Z]{2,3})[-_ ]?(\d{2})", s)
        if not m:
            return None, ["cc_formato_invalido"]
        s, defeitos = f"CC-{m[1]}-{m[2]}", ["cc_formato_corrigido"]
    if validos is not None and s not in validos:
        return None, defeitos + ["cc_inexistente"]
    return s, defeitos


PROT_RE = re.compile(r"PAG-?(\d{4})-?(\d{6})")


def parse_protocolo(v) -> tuple[str | None, list[str]]:
    """Normaliza o protocolo para PAG-AAAA-NNNNNN (o TXT de largura fixa vem sem hífens)."""
    if v is None or str(v).strip() == "":
        return None, ["protocolo_ausente"]
    m = PROT_RE.fullmatch(str(v).strip().upper())
    if not m:
        return None, ["protocolo_invalido"]
    return f"PAG-{m[1]}-{m[2]}", []


def parse_via(v) -> tuple[int, list[str]]:
    """Lê a via ("1ª via", "2", "2a") como 1 ou 2. Sem indicação, é a 1ª via."""
    if v is None or str(v).strip() == "":
        return 1, []
    m = re.search(r"\d", str(v))
    if not m or m[0] not in "12":
        return 1, ["via_invalida"]
    return int(m[0]), []


def conta_info(v) -> tuple[str | None, str | None]:
    """Devolve (conta_destino_bruta, tipo) com tipo 'conta' ou 'boleto'."""
    if v is None or str(v).strip() == "":
        return None, None
    s = str(v).strip()
    if s.upper().startswith("BOL") or re.fullmatch(r"\d{40,}", s):
        return s, "boleto"
    return s, "conta"
