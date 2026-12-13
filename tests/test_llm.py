"""Camada LLM, sem rede: cliente falso no lugar do Claude e servidor simulado no lugar do Ollama.

O foco é a validação: tudo o que o modelo devolve precisa estar escrito no pedido.
"""
import datetime as dt
import json

from apoio import ClienteFalso, pedido, rodar
from src.agente.extracao import extrair
from src.agente.llm import CamadaLLM, _aproximado_no_texto, _dia_no_texto, _mes_no_texto, _valor_no_texto
from src.agente.respostas import rascunho, verificar_resposta


# ------------------------------------------------------------------ plano B de extração
def test_llm_extracao_valida_campos():
    resp = json.dumps({"fornecedor": "Alfa Serviços Ltda", "folha": False, "data": "2026-03-10",
                       "mes": None, "valor": 1000.0, "valor_aproximado": False})
    llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
    ext = extrair(pedido("texto livre sobre Alfa Serviços Ltda, 1000 reais pagos no dia dez de março"))
    novo = llm.extrair(pedido("x"), ext)
    assert novo["extraido_por"] == "llm" and novo["data"] == dt.date(2026, 3, 10) and novo["valor"] == 1000.0
    assert novo["mes"] is None
    assert llm.cliente.chamadas[0]["output_config"]["format"]["type"] == "json_schema"


def test_llm_campos_precisam_estar_no_texto():
    assert _valor_no_texto(1254723.42, "salários (1254723 reais e 42 centavos)")
    assert not _valor_no_texto(12547.23, "salários (1254723 reais e 42 centavos)")   # dígitos cortados
    assert _valor_no_texto(1254723.42, "R$ 1.254.723,42") and _valor_no_texto(755.53, "(R$755.53)")
    assert not _dia_no_texto(26, "lá por ago/26")                                     # 26 é o ano
    assert _dia_no_texto(22, "no dia 22.07") and _dia_no_texto(21, "em vinte e um de outubro")
    assert _mes_no_texto(8, "lá por ago/26") and _mes_no_texto(7, "no dia 22.07") and _mes_no_texto(9, "no mês 9")
    assert not _mes_no_texto(1, "Recibo do que pagamos (R$7391.10)")                 # mês inventado


def test_llm_dia_inventado_vira_so_mes_e_folha_contraditoria_e_ignorada():
    resp = json.dumps({"fornecedor": "Alfa Serviços Ltda", "folha": True, "data": "2026-03-15",
                       "mes": None, "valor": None, "valor_aproximado": False})
    llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
    novo = llm.extrair(pedido("x"), extrair(pedido("Oi! Recibo do que pagamos à Alfa Serviços Ltda lá por mar/26?")))
    assert novo["data"] is None and novo["mes"] == 3                  # o dia 15 não está no texto
    assert novo["folha"] is False and novo["fornecedor_texto"] == "Alfa Serviços Ltda"


def test_llm_nao_aceita_fornecedor_inventado():
    resp = json.dumps({"fornecedor": "Empresa Inventada", "folha": False, "data": None,
                       "mes": None, "valor": None, "valor_aproximado": False})
    llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
    assert llm.extrair(pedido("x"), extrair(pedido("algo sem nome")))["fornecedor_texto"] is None


def test_llm_so_preenche_o_que_o_regex_nao_achou():
    resp = json.dumps({"fornecedor": "Alfa Serviços Ltda", "folha": False, "data": "2026-12-31",
                       "mes": None, "valor": 999.0, "valor_aproximado": False})
    llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
    ext = extrair(pedido("Oi! Recibo do que pagamos à Alfa Serviços Ltda em 10/03, R$ 1.000,00?"))
    novo = llm.extrair(pedido("x"), ext)
    assert novo["data"] == dt.date(2026, 3, 10) and novo["valor"] == 1000.0       # regex prevalece
    assert novo["fornecedor_texto"] == "Alfa Serviços Ltda"                       # LLM preencheu


def test_codigo_rele_o_valor_que_o_modelo_leu_errado():
    assert _valor_no_texto(7.5699, "(7.569,90)") == 7569.90           # ponto de milhar lido como decimal
    assert _valor_no_texto(24.388, "pagamento de 24.388,43") == 24388.43
    assert _valor_no_texto(5.07, "O valor foi 5.070,47.") == 5070.47
    assert _valor_no_texto(7501.12, "7501 reais e 12 centavos") == 7501.12
    assert _valor_no_texto(5.07, "do 19/05? O valor foi 5.070,47.") == 5070.47   # o 05 da data não é o valor
    assert _valor_no_texto(9.99, "pagamento de 7.569,90") is None      # número que não está no pedido


def test_folha_precisa_estar_escrita():
    resp = json.dumps({"fornecedor": None, "folha": True, "data": None, "mes": None, "valor": None,
                       "valor_aproximado": False})
    llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
    assert llm.extrair(pedido("x"), extrair(pedido("recibo do que pagamos à Alfa")))["folha"] is False
    assert llm.extrair(pedido("x"), extrair(pedido("recibo do pagamento dos salários")))["folha"] is True


def test_aproximado_so_com_palavra_que_diga_isso():
    def extrair_com(valor, texto):
        resp = json.dumps({"fornecedor": "Alfa Serviços Ltda", "folha": False, "data": None, "mes": None,
                           "valor": valor, "valor_aproximado": True})
        llm = CamadaLLM(cliente=ClienteFalso(resp), modelo="teste")
        return llm.extrair(pedido("x"), extrair(pedido(texto)))

    exato = extrair_com(3791.10, "Recibo do que pagamos à Alfa Serviços Ltda, 3791 reais e 10 centavos")
    assert exato["valor"] == 3791.10 and exato["valor_tolerancia"] == 0.01
    aprox = extrair_com(15.4, "Recibo do que pagamos à Alfa Serviços Ltda, algo perto de 15,4 mil reais")
    assert aprox["valor"] == 15400 and aprox["valor_tolerancia"] > 50
    sem_aviso = json.dumps({"fornecedor": None, "folha": False, "data": None, "mes": None, "valor": 1300,
                            "valor_aproximado": False})        # o modelo não avisou, mas o texto diz "perto de"
    llm = CamadaLLM(cliente=ClienteFalso(sem_aviso), modelo="teste")
    assert llm.extrair(pedido("x"), extrair(pedido("recibo de algo perto de 1,3 mil reais")))["valor"] == 1300
    assert _aproximado_no_texto(99000, "algo perto de 15,4 mil reais") is None


def test_data_iso_vale_e_dinheiro_nao_vira_dia():
    assert _mes_no_texto(8, "feito em 2026-08-14") and _dia_no_texto(14, "feito em 2026-08-14")
    assert not _dia_no_texto(1, "folha de outubro, no valor de R$ 1.572.281,03")
    # O número do mês não é o dia: "3º mês" já causou um envio indevido na rodada 3 do teste.
    assert not _dia_no_texto(3, "no 3º mês do ano") and not _dia_no_texto(1, "pago (no mês 1)?")
    assert not _dia_no_texto(8, "no dia 14.08") and _dia_no_texto(1, "no dia 1 do mês 8")
    assert not _dia_no_texto(20, "em vinte e oito de janeiro") and not _dia_no_texto(8, "em vinte e oito de janeiro")
    assert _dia_no_texto(28, "em vinte e oito de janeiro") and _dia_no_texto(20, "em vinte de maio")
    assert not _dia_no_texto(8, "feito em 2026-08-14") and _dia_no_texto(1, "em 1º de agosto")
    assert not _mes_no_texto(3, "Maré Consultoria EPP") and not _mes_no_texto(5, "preciso de mais um recibo")
    assert _mes_no_texto(3, "em dez de março") and _mes_no_texto(3, "lá por mar/26")


# ------------------------------------------------------------------ provedor local (Ollama)
def test_ollama_formato_e_falha_de_conexao(monkeypatch):
    import io, urllib.error, urllib.request
    enviados = []

    def resposta_ok(req, timeout):
        enviados.append(json.loads(req.data))
        corpo = {"message": {"content": json.dumps({"fornecedor": "Alfa Serviços Ltda", "folha": False,
                 "data": None, "mes": 3, "valor": None, "valor_aproximado": False})},
                 "prompt_eval_count": 300, "eval_count": 40, "done_reason": "stop"}
        return io.BytesIO(json.dumps(corpo).encode())

    monkeypatch.setattr(urllib.request, "urlopen", resposta_ok)
    llm = CamadaLLM(provedor="ollama")
    novo = llm.extrair(pedido("x"), extrair(pedido("Oi! Recibo do que pagamos à Alfa Serviços Ltda no mês 3?")))
    assert novo["fornecedor_texto"] == "Alfa Serviços Ltda" and novo["mes"] == 3
    assert "format" in enviados[0] and "fallbacks" not in enviados[0] and llm.uso.tokens_entrada == 300

    def fora_do_ar(req, timeout):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", fora_do_ar)
    ext = extrair(pedido("Oi! Recibo do que pagamos à Alfa Serviços Ltda?"))
    assert llm.extrair(pedido("x"), ext) == ext and "conexao_local" in llm.uso.erros[0]


# ------------------------------------------------------------------ reescrita da resposta
def test_llm_rascunho_rejeitado_se_vazar_conta_ou_perder_fato(base):
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    original = rascunho(pedido("x"), d)
    vaza = CamadaLLM(cliente=ClienteFalso("Oi! Segue, conta 341/1234/56789-0."), modelo="t", reescrever_rascunhos=True)
    assert vaza.reescrever(pedido("x"), d, original, verificar_resposta) == original
    perde = CamadaLLM(cliente=ClienteFalso("Oi! Segue o comprovante."), modelo="t", reescrever_rascunhos=True)
    assert perde.reescrever(pedido("x"), d, original, verificar_resposta) == original
    assert vaza.uso.rejeitadas_pelo_guarda_corpo == 1


def test_llm_recusa_mantem_template(base):
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    original = rascunho(pedido("x"), d)
    llm = CamadaLLM(cliente=ClienteFalso("", stop="refusal"), modelo="t", reescrever_rascunhos=True)
    assert llm.reescrever(pedido("x"), d, original, verificar_resposta) == original
    assert llm.uso.recusas == 1
