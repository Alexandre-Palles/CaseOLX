"""Funções de apoio compartilhadas pelos testes do agente (sem rede e sem a base do case)."""
import datetime as dt
from types import SimpleNamespace

from src.agente.extracao import extrair
from src.agente.motor import decidir

RECEBIDO = dt.datetime(2026, 11, 20, 10, 0)


def pedido(texto, area="marketing", canal="csv"):
    """Um pedido mínimo, de um solicitante cadastrado da área indicada."""
    return {"id_pedido": "PED-1", "canal": canal, "texto": texto, "recebido_em": RECEBIDO,
            "area": area, "area_nome": area.title(), "solicitante": "Ana Teste", "solicitante_cadastrado": True}


def rodar(base, texto, area="marketing"):
    """Extrai e decide um pedido de ponta a ponta (sem LLM)."""
    p = pedido(texto, area)
    return decidir(p, extrair(p), base)


class ClienteFalso:
    """Imita o cliente do Claude: devolve sempre o mesmo texto e guarda os parâmetros de cada chamada."""

    def __init__(self, texto, stop="end_turn"):
        self.texto, self.stop, self.chamadas = texto, stop, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.chamadas.append(kw)
        return SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text=self.texto)],
                               usage=SimpleNamespace(input_tokens=100, output_tokens=20))
