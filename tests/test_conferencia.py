"""Segunda leitura pela IA: comparação das leituras, prioridade da revisão e limites do que a IA pode fazer."""
import datetime as dt
import json

from apoio import ClienteFalso, pedido
from src.agente.conferencia import SegundaLeitura, comparar, precisa_conferir, revisao_humana, sem_regex
from src.agente.extracao import extrair
from src.agente.llm import CamadaLLM
from src.agente.motor import decidir

TEXTO = "Preciso do comprovante da Horizonte (500,00) para a prestação de contas."


def resposta(**campos):
    return json.dumps(dict({"fornecedor": "Horizonte", "folha": False, "data": None, "mes": None,
                            "valor": 500.0, "valor_aproximado": False}, **campos))


def conferir(base, tmp_path, **campos):
    p = pedido(TEXTO)
    ext = extrair(p)
    d = decidir(p, ext, base)
    llm = CamadaLLM(cliente=ClienteFalso(resposta(**campos)), modelo="teste")
    lida = SegundaLeitura("teste", llm, tmp_path).ler(p, ext)
    return d, comparar(ext, lida, base), llm


def test_ia_confirma_a_leitura_das_regras(base, tmp_path):
    d, (resultado, campos), _ = conferir(base, tmp_path)
    assert (resultado, campos) == ("confirmou", [])
    assert revisao_humana(d, resultado, campos).startswith("3")           # continua na revisão, no fim da fila


def test_divergencia_vai_para_o_inicio_da_revisao_e_nao_muda_a_acao(base, tmp_path):
    d, (resultado, campos), _ = conferir(base, tmp_path, fornecedor="prestação de contas")
    assert resultado == "divergiu" and campos == ["fornecedor"] and d.acao == "enviar"
    assert revisao_humana(d, resultado, campos).startswith("1")


def test_campo_inventado_pela_ia_e_descartado_antes_de_comparar(base, tmp_path):
    _, (resultado, campos), _ = conferir(base, tmp_path, data="2026-03-10")          # data que não está no pedido
    assert resultado == "confirmou"
    _, (resultado, campos), _ = conferir(base, tmp_path / "b", valor=999.0)          # valor que não está no pedido
    assert (resultado, campos) == ("incompleta", ["valor"])


def test_ia_nao_recebe_o_que_as_regras_acharam(base, tmp_path):
    _, _, llm = conferir(base, tmp_path)
    vazio = sem_regex(extrair(pedido(TEXTO)))
    assert vazio["fornecedor_texto"] is None and vazio["valor"] is None
    assert llm.cliente.chamadas[0]["messages"][0]["content"] == f"<pedido>\n{TEXTO}\n</pedido>"


def test_leitura_guardada_dispensa_o_modelo(base, tmp_path):
    conferir(base, tmp_path)
    p = pedido(TEXTO)
    assert SegundaLeitura("teste", None, tmp_path).ler(p, extrair(p))["valor"] == 500.0
    assert SegundaLeitura("outro", None, tmp_path).ler(p, extrair(p)) is None       # sem leitura e sem modelo


def test_divergencia_de_data_e_valor(base):
    regras = dict(extrair(pedido(TEXTO)), data=dt.date(2026, 3, 10))
    ia = dict(regras, data=dt.date(2026, 10, 3), valor=50.0)
    assert comparar(regras, ia, base) == ("divergiu", ["data", "valor"])


def test_quais_pedidos_a_ia_confere(base):
    def d(texto, area="marketing"):
        p = pedido(texto, area)
        return decidir(p, extrair(p), base)
    assert precisa_conferir(d(TEXTO))                                                       # nome abreviado
    assert precisa_conferir(d("Preciso do comprovante da Zênite Obras Ltda (5,00) para a prestação de contas."))
    certo = d("Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    assert not precisa_conferir(certo) and precisa_conferir(certo, "todos")
