"""Padronização de datas, valores, CNPJ, centros de custo e nomes, com os defeitos vistos na base."""
import datetime as dt

import pytest

from src.comprovantes import normalize as N


@pytest.mark.parametrize("bruto,esperado", [
    ("2026-07-02", dt.date(2026, 7, 2)),
    ("08-jun-2026", dt.date(2026, 6, 8)),
    ("26/02/26", dt.date(2026, 2, 26)),
    ("16/03/2026", dt.date(2026, 3, 16)),
    ("20261014", dt.date(2026, 10, 14)),
    (46035, dt.date(2026, 1, 13)),                      # serial do Excel
    (dt.datetime(2026, 9, 14), dt.date(2026, 9, 14)),
])
def test_parse_data_formatos(bruto, esperado):
    assert N.parse_data(bruto)[0] == esperado


def test_parse_data_ano_errado_corrigido_e_sinalizado():
    d, defeitos = N.parse_data("20271014")
    assert d == dt.date(2026, 10, 14)
    assert "data_ano_fora_de_2026" in defeitos


def test_parse_data_dia_mes_invertidos():
    d, defeitos = N.parse_data("11/13/2026")
    assert d == dt.date(2026, 11, 13)
    assert "data_dia_mes_invertidos" in defeitos


def test_parse_data_impossivel_vira_none():
    assert N.parse_data("30/02/2026") == (None, ["data_invalida"])


@pytest.mark.parametrize("bruto,esperado", [
    ("R$ 26.713,30", 26713.30), ("5073,90", 5073.90), ("5941.69", 5941.69),
    ("1.030,89", 1030.89), (476.52, 476.52), ("R$ 1.234", 1234.0),
])
def test_parse_valor_formatos(bruto, esperado):
    assert N.parse_valor(bruto) == (esperado, [])


def test_parse_valor_negativo_vira_positivo_sinalizado():
    assert N.parse_valor("-8.703,09") == (8703.09, ["valor_negativo"])


def test_parse_valor_ausente():
    assert N.parse_valor(None) == (None, ["valor_ausente"])
    assert N.parse_valor("0,00") == (None, ["valor_zero"])


@pytest.mark.parametrize("bruto,esperado", [
    ("Transferência PIX", "PIX"), ("pix", "PIX"), ("Transf. TED", "TED"),
    ("boleto bancário", "BOL"), ("Bol.", "BOL"), ("BOLETO", "BOL"),
])
def test_parse_forma(bruto, esperado):
    assert N.parse_forma(bruto)[0] == esperado


def test_parse_cnpj():
    assert N.parse_cnpj("99300172000100") == ("99.300.172/0001-00", [])
    assert N.parse_cnpj("99.3O0.241/0001-00") == ("99.300.241/0001-00", ["cnpj_letra_O_no_lugar_de_zero"])
    assert N.parse_cnpj("99.300.697/0001-0")[0] is None


def test_parse_cc():
    validos = {"CC-JUR-05", "CC-MKT-03"}
    assert N.parse_cc("CC-JUR-05", validos) == ("CC-JUR-05", [])
    assert N.parse_cc("CCJUR05", validos) == ("CC-JUR-05", ["cc_formato_corrigido"])
    assert N.parse_cc("MKT-03", validos) == ("CC-MKT-03", ["cc_formato_corrigido"])
    assert N.parse_cc("CC-JUR-92", validos) == (None, ["cc_inexistente"])


def test_parse_protocolo_sem_hifens():
    assert N.parse_protocolo("PAG2026139293") == ("PAG-2026-139293", [])
    assert N.parse_protocolo("PAG202")[0] is None


def test_mojibake_e_chave_de_nome():
    assert N.fix_mojibake("ManutenÃ§Ã£o")[0] == "Manutenção"
    assert N.nome_chave("Fontes &amp; Carvalho  Materiais S.A.") == N.nome_chave("FONTES & CARVALHO MATERIAIS S.A.")
