"""Quanto vale a segunda leitura da IA? Duas perguntas, com as leituras já guardadas (não chama o modelo).

1. Alarme falso: nos 200 pedidos com gabarito, as regras leram tudo certo. Quantas vezes a IA
   divergiu à toa?
2. Detecção: se as regras lessem errado, a IA perceberia? Um erro de leitura é plantado em cada
   pedido (valor, data ou fornecedor trocado) e conta-se quantos a comparação aponta.

Também resume a conferência dos pedidos de risco da base inteira.

Uso:
    python -m src.avaliacao.avaliar_conferencia
Saída: output/validacao/conferencia_ia.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import random
from collections import Counter
from pathlib import Path

import pandas as pd

from src.agente.conferencia import SegundaLeitura, comparar, precisa_conferir
from src.agente.motor import decidir
from src.agente.ollama import MODELO_PADRAO
from .validar import SEMENTE, _carregar

RESULTADOS = ("confirmou", "incompleta", "divergiu")


def plantar_erro(ext: dict, campo: str, outros_nomes: list[str], rng: random.Random) -> dict | None:
    """Cópia da leitura das regras com um erro em `campo`, ou None se o pedido não tem esse campo."""
    if campo == "valor" and ext["valor"] is not None:
        return dict(ext, valor=round(ext["valor"] * rng.choice([0.1, 10, 1.07]), 2))   # vírgula fora do lugar ou dígito errado
    if campo == "data" and ext["data"] and ext["relativa"] is None:
        return dict(ext, data=ext["data"] + dt.timedelta(days=rng.choice([-30, -1, 1, 30])))
    if campo == "data" and ext["mes"]:
        return dict(ext, mes=ext["mes"] % 12 + 1)
    if campo == "fornecedor" and ext["fornecedor_texto"]:
        return dict(ext, fornecedor_texto=rng.choice(outros_nomes))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="data/raw/base_candidato", type=Path)
    ap.add_argument("--processed", default="data/processed", type=Path)
    ap.add_argument("--saida", default="output/validacao", type=Path)
    ap.add_argument("--modelo", default=MODELO_PADRAO)
    a = ap.parse_args()
    _, base, pedidos, exts = _carregar(a.base, a.processed)
    treino = set(pd.read_csv(a.base / "treino" / "respostas_treino.csv", dtype=str)["id_pedido"])
    leitura = SegundaLeitura(a.modelo)
    rng = random.Random(SEMENTE)
    nomes = sorted({e["fornecedor_texto"] for e in exts.values() if e["fornecedor_texto"]})

    natural, plantados, riscos, campos_risco, sem_leitura, divergencias = Counter(), Counter(), Counter(), Counter(), 0, []
    for p in pedidos:
        ext = exts[p["id_pedido"]]
        d = decidir(p, ext, base)
        risco = precisa_conferir(d)
        if not risco and p["id_pedido"] not in treino:
            continue
        lida = leitura.ler(p, ext)
        if lida is None:
            sem_leitura += 1
            continue
        resultado, campos = comparar(ext, lida, base)
        if risco:
            grupo = "envio com sinal de risco" if d.acao == "enviar" else "fornecedor não encontrado"
            riscos[(grupo, resultado)] += 1
            if resultado != "confirmou":
                campos_risco.update((grupo, resultado, c) for c in campos)
            if resultado == "divergiu":
                divergencias.append((grupo, p["id_pedido"], campos, ext, lida))
        if p["id_pedido"] in treino:
            natural[resultado] += 1
            for campo in ("fornecedor", "data", "valor"):
                errada = plantar_erro(ext, campo, nomes, rng)
                if errada:
                    res, cs = comparar(errada, lida, base)
                    plantados[(campo, "apontou" if res == "divergiu" and campo in cs else
                               "avisou que não leu" if campo in cs else "não percebeu")] += 1

    pct = lambda x, n: f"{x} ({x / n:.1%})".replace(".", ",") if n else "0"
    n = sum(natural.values())
    md = ["# Segunda leitura da IA: quanto ela ajuda", "",
          f"Gerado por `python -m src.avaliacao.avaliar_conferencia`. Modelo: `{a.modelo}`. A IA lê o pedido sem ver "
          "o que as regras acharam; o código compara as duas leituras.", "",
          f"## Alarme falso, nos {n} pedidos com gabarito", "",
          "As regras leram certo todos eles, então toda divergência é alarme falso.", "",
          "| Resultado | Pedidos |", "|---|---|"]
    md += [f"| {r} | {pct(natural[r], n)} |" for r in RESULTADOS]
    md += ["", "## Detecção de erros plantados nas regras", "",
           "Em cada pedido com gabarito, a leitura das regras foi estragada de propósito, um campo por vez.", "",
           "| Campo estragado | Testes | IA apontou o erro | IA avisou que não leu o campo | Não percebeu |", "|---|---|---|---|---|"]
    for campo in ("fornecedor", "data", "valor"):
        c = [plantados[(campo, x)] for x in ("apontou", "avisou que não leu", "não percebeu")]
        md.append(f"| {campo} | {sum(c)} | " + " | ".join(pct(x, sum(c)) for x in c) + " |")
    md += ["", "## Conferência dos pedidos de risco da base", "",
           "| Grupo | Conferidos | Confirmou | Incompleta | Divergiu |", "|---|---|---|---|---|"]
    for grupo in ("envio com sinal de risco", "fornecedor não encontrado"):
        c = [riscos[(grupo, r)] for r in RESULTADOS]
        md.append(f"| {grupo} | {sum(c)} | " + " | ".join(pct(x, sum(c)) for x in c) + " |")
    md += ["", f"Pedidos ainda sem leitura da IA: {sem_leitura}.", "", "Campos envolvidos: " +
           ("; ".join(f"{g}, {r}, {c}: {q}" for (g, r, c), q in campos_risco.most_common()) or "nenhum") + "."]
    texto = "\n".join(md) + "\n"
    (a.saida / "conferencia_ia.md").write_text(texto, encoding="utf-8")
    print(texto)
    for grupo, pid, campos, ext, lida in divergencias:
        quem = lambda e: {k: str(e[k]) for k in ("fornecedor_texto", "folha", "data", "mes", "valor") if e[k]}
        print(pid, campos, "| regras", quem(ext), "| IA", quem(lida), "|", ext["texto_util"][:140])


if __name__ == "__main__":
    main()
