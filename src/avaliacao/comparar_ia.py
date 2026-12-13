"""Regex x IA na MESMA massa de teste: os 200 pedidos com gabarito, com o texto original.

Três versões leem cada pedido; as três usam o mesmo motor de regras para decidir:
  regex          a solução entregue;
  ia_validada    a IA lê tudo, e o código só aceita campos que estejam escritos no pedido;
  ia_pura        a IA lê tudo, e a resposta dela é usada sem nenhuma conferência.

A IA não recebe nada do que o regex achou. Única exceção: "ontem" é resolvido pelo código a partir
da data de recebimento, porque é conta de calendário e a IA não recebe essa data.

Uso:
    python -m src.avaliacao.comparar_ia --provedor ollama     # modelo local gratuito
    python -m src.avaliacao.comparar_ia                       # Claude (requer credencial da API)

As respostas da IA ficam guardadas em data/processed/ (fora do Git, pois trazem o gabarito). Se a
execução parar, rodar de novo continua de onde parou; com tudo guardado, só refaz o relatório.
Saída: output/validacao/comparacao_ia_<modelo>.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import pandas as pd

from src.comprovantes.cadastro import carregar_cadastro
from src.agente.conferencia import sem_regex
from src.agente.extracao import extrair
from src.agente.llm import CamadaLLM, _SISTEMA_EXTRACAO
from src.agente.motor import Base, decidir
from src.agente.pedidos import carregar_pedidos

VERSOES = {"regex": "Regex (entregue)", "ia_validada": "IA com validações", "ia_pura": "IA sem validações"}


def usar_sem_conferir(resposta: str | None, vazio: dict) -> dict:
    """Converte o JSON da IA nos campos do agente sem verificar se estão no texto."""
    try:
        d = json.loads(resposta or "")
    except json.JSONDecodeError:
        return vazio
    try:
        data = dt.date.fromisoformat(d.get("data") or "")
    except ValueError:
        data = None
    valor = d.get("valor") or None
    return dict(vazio, extraido_por="llm", fornecedor_texto=d.get("fornecedor") or None, folha=bool(d.get("folha")),
                data=vazio["data"] or data, mes=None if (vazio["data"] or data) else d.get("mes"), valor=valor,
                valor_tolerancia=None if valor is None else
                max(50.01, 0.005 * valor) if d.get("valor_aproximado") else 0.01)


def medidas(df: pd.DataFrame, v: str) -> dict:
    """Todas as medidas de uma versão, como (acertos, total) ou contagem."""
    acao, gab = df[f"{v}_acao"], df.gab_acao
    envia, certo = acao == "enviar", df[f"{v}_protocolo"] == df.gab_protocolo
    m = {"Acerto da ação": ((acao == gab).sum(), len(df))}
    for a, rotulo in (("enviar", "enviar"), ("pedir_informacao", "pedir informação"), ("escalar", "escalar")):
        m[f"— quando o certo é {rotulo}"] = ((acao == gab)[gab == a].sum(), (gab == a).sum())
    m["Envios com o comprovante certo"] = ((envia & certo)[gab == "enviar"].sum(), (gab == "enviar").sum())
    m["Envios indevidos (o certo era não enviar)"] = int((envia & (gab != "enviar")).sum())
    m["Envios do comprovante errado"] = int((envia & ~certo & (gab == "enviar")).sum())
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="data/raw/base_candidato", type=Path)
    ap.add_argument("--processed", default="data/processed", type=Path)
    ap.add_argument("--saida", default="output/validacao", type=Path)
    ap.add_argument("--provedor", default="anthropic", choices=["anthropic", "ollama"])
    ap.add_argument("--modelo", default=None)
    ap.add_argument("--sufixo", default="", help="acrescentado ao nome dos arquivos de saída")
    a = ap.parse_args()

    cad = carregar_cadastro(a.base / "centros_de_custo.xlsx")
    todos = pd.read_csv(a.processed / "comprovantes.csv", dtype=str)
    base = Base(pd.read_csv(a.processed / "pagamentos.csv", dtype=str), cad,
                sem_protocolo=todos[todos["protocolo"].isna()])
    gab = pd.read_csv(a.base / "treino" / "respostas_treino.csv", dtype=str).fillna("").set_index("id_pedido")
    pedidos = [p for p in carregar_pedidos(a.base, cad) if p["id_pedido"] in gab.index]

    llm = CamadaLLM(modelo=a.modelo, provedor=a.provedor)
    nome = llm.modelo.replace("claude-", "").replace(":", "-")
    # A versão do prompt entra no nome: mudou o prompt, as respostas guardadas não servem mais.
    versao = hashlib.sha256(_SISTEMA_EXTRACAO.encode()).hexdigest()[:8]
    guardadas = a.processed / f"respostas_ia_{nome}_{versao}.jsonl"
    nome += a.sufixo
    cache = {}
    if guardadas.exists():
        cache = {r["id_pedido"]: r for r in map(json.loads, guardadas.read_text(encoding="utf-8").splitlines())}

    chamar = llm._chamar
    linhas = []
    for i, p in enumerate(pedidos, 1):
        pid, g = p["id_pedido"], gab.loc[p["id_pedido"]]
        ext = extrair(p)
        vazio = sem_regex(ext)
        if pid not in cache:
            # Guarda a resposta crua para usar a MESMA resposta nas duas versões com IA.
            inicio, ent, sai = time.perf_counter(), llm.uso.tokens_entrada, llm.uso.tokens_saida
            recebida = {}
            llm._chamar = lambda *args, **kw: recebida.setdefault("r", chamar(*args, **kw))
            llm.extrair(p, vazio)
            if recebida["r"] is None:            # falha de conexão: não guarda, para tentar de novo depois
                print(f"  {pid}: sem resposta ({llm.uso.erros[-1:]})", flush=True)
                continue
            cache[pid] = {"id_pedido": pid, "resposta": recebida["r"], "segundos": time.perf_counter() - inicio,
                          "entrada": llm.uso.tokens_entrada - ent, "saida": llm.uso.tokens_saida - sai}
            with guardadas.open("a", encoding="utf-8") as f:
                f.write(json.dumps(cache[pid], ensure_ascii=False) + "\n")
        resposta = cache[pid]["resposta"]
        llm._chamar = lambda *args, **kw: resposta
        exts = {"regex": ext, "ia_validada": llm.extrair(p, vazio), "ia_pura": usar_sem_conferir(resposta, vazio)}
        linha = {"id_pedido": pid, "texto": ext["texto_util"], "gab_acao": g["acao"],
                 "gab_protocolo": g["protocolo"] if g["acao"] == "enviar" else "", "resposta_ia": resposta}
        for v, e in exts.items():
            d = decidir(p, e, base)
            linha[f"{v}_acao"], linha[f"{v}_regra"] = d.acao, d.regra
            linha[f"{v}_protocolo"] = (d.pagamento["protocolo"] or "") if d.acao == "enviar" else ""
            for c in ("fornecedor_texto", "folha", "data", "mes", "valor"):
                linha[f"{v}_{c}"] = e[c]
        linhas.append(linha)
        if i % 10 == 0:
            print(f"  {i}/{len(pedidos)}", flush=True)

    df = pd.DataFrame(linhas)
    df.to_csv(a.processed / f"comparacao_ia_{nome}.csv", index=False, encoding="utf-8")
    uso = pd.DataFrame([cache[i] for i in df.id_pedido])

    res = {v: medidas(df, v) for v in VERSOES}
    fmt = lambda x: f"{x[0]}/{x[1]} ({x[0] / x[1]:.1%})".replace(".", ",") if isinstance(x, tuple) else str(x)
    md = [f"# Regex x IA nos mesmos {len(df)} pedidos com gabarito", "",
          f"Gerado por `python -m src.avaliacao.comparar_ia`. Modelo: `{llm.modelo}` ({a.provedor}).",
          "As três versões usam o mesmo motor de regras; muda só quem lê o pedido.", "",
          "| Medida | " + " | ".join(VERSOES.values()) + " |", "|---|---|---|---|"]
    md += [f"| {k} | " + " | ".join(fmt(res[v][k]) for v in VERSOES) + " |" for k in res["regex"]]
    md += ["", f"Pedidos sem resposta da IA, fora da conta: {len(pedidos) - len(df)}.", "", "## Uso da IA", "",
           "| Item | Valor |", "|---|---|",
           f"| Tempo por pedido (média) | {uso.segundos.mean():.1f} s |".replace(".", ","),
           f"| Tempo total | {uso.segundos.sum() / 60:.0f} min |",
           f"| Tokens de entrada / saída | {uso.entrada.sum()} / {uso.saida.sum()} |"]
    texto = "\n".join(md) + "\n"
    (a.saida / f"comparacao_ia_{nome}.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
