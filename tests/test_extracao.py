"""Etapa 1: extrair fornecedor, data e valor do texto, e decidir quando chamar o plano B (LLM)."""
import datetime as dt

import pytest

from apoio import pedido
from src.agente.extracao import extrair, precisa_llm


def test_extracao_valor_aproximado_e_data_por_extenso():
    e = extrair(pedido("Podem mandar o comprovante da Alfa Serviços Ltda paga em 13 de maio? Foi cerca de R$ 8,2 mil."))
    assert e["fornecedor_texto"] == "Alfa Serviços Ltda"
    assert e["data"] == dt.date(2026, 5, 13)
    assert e["valor"] == 8200 and e["valor_tolerancia"] == pytest.approx(50.01)


def test_extracao_ontem_e_email():
    p = pedido("Olá, time financeiro,\n\nPreciso do comprovante do pagamento da Beta Sistemas S.A. que saiu ontem.\n\nObrigado,\nAna Teste\nTech", canal="email")
    e = extrair(p)
    assert e["fornecedor_texto"] == "Beta Sistemas S.A."
    assert e["data"] == dt.date(2026, 11, 19)


def test_gatilho_do_plano_b():
    # Regex entende: não aciona.
    assert not precisa_llm(extrair(pedido("Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")))
    assert not precisa_llm(extrair(pedido("Pode me mandar o comprovante da Alfa Serviços Ltda?")))
    # Frase fora do padrão: nenhum fornecedor reconhecido.
    assert precisa_llm(extrair(pedido("Oi! Vocês têm o recibo do que pagamos à Alfa Serviços Ltda? Valeu")))
    # Fornecedor reconhecido, mas a data está num formato desconhecido ("10.03").
    assert precisa_llm(extrair(pedido("Pode me mandar o comprovante da Alfa Serviços Ltda? Foi no dia 10.03")))
