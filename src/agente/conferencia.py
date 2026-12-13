"""Segunda leitura pela IA: ela lê o pedido sem ver o que as regras acharam, e o código compara.

Como as duas partes trabalham juntas:
  1. as regras (extracao.py + motor.py) leem o pedido e decidem;
  2. nos pedidos de risco, a IA lê o MESMO texto, do zero, e devolve fornecedor, data e valor;
  3. o código compara as duas leituras e define a ordem da revisão humana.

A IA só acrescenta cautela: uma divergência põe o envio no início da fila de revisão humana. Ela nunca
autoriza um envio, nunca muda a ação e nunca vê a permissão. Assim, um erro dela custa uma
conferência a mais, e não um comprovante para a pessoa errada.

As leituras ficam em output/ia/, para que a execução dê o mesmo resultado em qualquer computador,
com ou sem modelo instalado. Só os pedidos ainda não lidos chamam o modelo.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from .llm import _SISTEMA_EXTRACAO, CamadaLLM, Uso

PASTA = Path("output/ia")
# A versão do prompt entra no nome do arquivo: mudou o prompt, as leituras antigas não servem mais.
VERSAO_PROMPT = hashlib.sha256(_SISTEMA_EXTRACAO.encode()).hexdigest()[:8]


def sem_regex(ext: dict) -> dict:
    """Apaga tudo o que as regras acharam, para a IA ler do zero.

    Única exceção: "ontem" continua resolvido pelo código a partir da data de recebimento, porque é
    conta de calendário e a IA não recebe essa data.
    """
    return dict(ext, fornecedor_texto=None, folha=False, mes=None, valor=None, valor_tolerancia=None,
                data=ext["data"] if ext["relativa"] == "ontem" else None)


def precisa_conferir(d, escopo: str = "riscos") -> bool:
    """Quais pedidos a IA confere.

    riscos: envios com sinal de risco (nome abreviado ou com erro, valor aproximado, centro de custo
            ou data deduzidos) e fornecedores que as regras não encontraram;
    todos:  todos os pedidos (viável com um modelo em nuvem; lento no modelo local).
    """
    nao_achou = d.regra == "regra_5" and "não encontrado" in d.motivo
    return escopo == "todos" or (d.acao == "enviar" and bool(d.sinais)) or nao_achou


def comparar(regras: dict, ia: dict, base) -> tuple[str, list[str]]:
    """Compara as duas leituras, campo a campo.

    Devolve (resultado, campos):
      confirmou  a IA leu os mesmos campos que as regras;
      divergiu   a IA leu algo diferente em pelo menos um campo (listados);
      incompleta a IA não contradiz, mas deixou de ler algum campo (listados).
    """
    divergentes, faltando = [], []

    def conferir(campo, tem_regras, tem_ia, iguais):
        if tem_regras and not tem_ia:
            faltando.append(campo)
        elif tem_ia and not (tem_regras and iguais()):
            divergentes.append(campo)

    if regras["folha"] or ia["folha"]:
        if regras["folha"] != ia["folha"]:
            (divergentes if ia["folha"] or ia["fornecedor_texto"] else faltando).append("folha")
    else:
        # Nomes iguais são os que levam ao mesmo fornecedor: "Alfa Ltda." e "Alfa Ltda" valem o mesmo.
        a, b = regras["fornecedor_texto"], ia["fornecedor_texto"]
        conferir("fornecedor", bool(a), bool(b), lambda: a.strip(" .").lower() == b.strip(" .").lower()
                 or bool(set(base.resolver_fornecedor(a)[0]) & set(base.resolver_fornecedor(b)[0])))
    conferir("data", bool(regras["data"] or regras["mes"]), bool(ia["data"] or ia["mes"]),
             lambda: (regras["data"], regras["mes"]) == (ia["data"], ia["mes"]))
    conferir("valor", regras["valor"] is not None, ia["valor"] is not None,
             lambda: abs(regras["valor"] - ia["valor"]) <= max(regras["valor_tolerancia"], ia["valor_tolerancia"]))
    if divergentes:
        return "divergiu", divergentes
    return ("incompleta", faltando) if faltando else ("confirmou", [])


def revisao_humana(d, resultado: str | None, campos: list[str]) -> str:
    """O que a pessoa precisa conferir antes de o comprovante sair, em ordem de prioridade (1 = primeiro)."""
    if d.acao != "enviar":
        return ""
    if resultado == "divergiu":
        return f"1 - IA leu diferente: {', '.join(campos)}"
    if d.sinais:
        return "3 - sinal de risco, IA confirmou a leitura" if resultado == "confirmou" else "2 - sinal de risco"
    return ""


class SegundaLeitura:
    """Lê com a IA e guarda cada resposta. Sem `llm`, usa só as leituras já guardadas."""

    def __init__(self, modelo: str, llm: CamadaLLM | None = None, pasta: Path = PASTA):
        self.llm, self.modelo = llm, modelo
        self.arquivo = pasta / f"leituras_{modelo.replace('claude-', '').replace(':', '-')}_{VERSAO_PROMPT}.jsonl"
        self.guardadas = {}
        if self.arquivo.exists():
            linhas = self.arquivo.read_text(encoding="utf-8").splitlines()
            self.guardadas = {r["id_pedido"]: r for r in map(json.loads, linhas)}

    def ler(self, pedido: dict, ext: dict) -> dict | None:
        """Campos lidos pela IA e validados pelo código, ou None se não há leitura deste pedido."""
        pid, vazio = pedido["id_pedido"], sem_regex(ext)
        if pid not in self.guardadas:
            if self.llm is None:
                return None
            inicio, recebida = time.perf_counter(), {}
            chamar = self.llm._chamar
            self.llm._chamar = lambda *a, **kw: recebida.setdefault("r", chamar(*a, **kw))
            try:
                self.llm.extrair(pedido, vazio)
            finally:
                self.llm._chamar = chamar
            if recebida.get("r") is None:                 # falha de conexão: não guarda, tenta na próxima vez
                return None
            self.guardadas[pid] = {"id_pedido": pid, "resposta": recebida["r"],
                                   "segundos": round(time.perf_counter() - inicio, 1)}
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            with self.arquivo.open("a", encoding="utf-8") as f:
                f.write(json.dumps(self.guardadas[pid], ensure_ascii=False) + "\n")
        return validar_resposta(pedido, vazio, self.guardadas[pid]["resposta"])


def validar_resposta(pedido: dict, vazio: dict, resposta: str) -> dict:
    """Passa uma resposta já recebida pelas mesmas validações do plano B (tudo precisa estar escrito no pedido)."""
    leitor = CamadaLLM.__new__(CamadaLLM)                 # só as validações: não abre cliente de API
    leitor.uso = Uso()
    leitor._chamar = lambda *a, **kw: resposta
    return leitor.extrair(pedido, vazio)
