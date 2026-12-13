"""Roda o agente nos 8.000 pedidos, gera predicoes.csv e avalia no conjunto de treino.

Uso:
    python -m src.agente.executar                          # regras + leituras da IA já guardadas
    python -m src.agente.executar --conferir               # + a IA lê os pedidos de risco que faltam
    python -m src.agente.executar --conferir --escopo todos    # a IA confere todos os pedidos
    python -m src.agente.executar --llm                    # + plano B: a IA lê o que o regex não entende
    python -m src.agente.executar --llm-rascunhos          # + reescrita dos rascunhos de envio
    python -m src.agente.executar --llm-rascunhos --llm-limite 200   # reescrita só numa amostra

Com `--provedor ollama`, a conferência e o plano B usam um modelo local gratuito.

Pré-requisito: data/processed/ gerado por `python -m src.comprovantes.consolidar`.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

import pandas as pd

from src.comprovantes.cadastro import carregar_cadastro
from .conferencia import SegundaLeitura, comparar, precisa_conferir, revisao_humana
from .extracao import extrair, precisa_llm
from .motor import Base, decidir
from .ollama import MODELO_PADRAO as MODELO_LOCAL
from .pedidos import carregar_pedidos
from .respostas import campo_protocolo, candidatos_sem_protocolo, rascunho, verificar_resposta

COLUNAS = ["id_pedido", "acao", "protocolo", "arquivo", "justificativa", "resposta_rascunho"]


def processar(base_dir: Path, processed: Path, llm=None, leitura: SegundaLeitura | None = None,
              escopo: str = "riscos", plano_b: bool = True) -> list[dict]:
    """Passa cada pedido pelas etapas: extrair -> (plano B) -> decidir -> conferir com a IA -> rascunho -> verificar.

    A conferência (`leitura`) não muda a ação: ela define a ordem da revisão humana (ver conferencia.py).
    Devolve uma linha por pedido, com as colunas do entregável e as de diagnóstico.
    """
    cad = carregar_cadastro(base_dir / "centros_de_custo.xlsx")
    # Registros sem protocolo não estão em pagamentos.csv (que é 1 por protocolo),
    # mas entram na busca: um pedido pode estar falando justamente deles.
    todos = pd.read_csv(processed / "comprovantes.csv", dtype=str)
    base = Base(pd.read_csv(processed / "pagamentos.csv", dtype=str), cad,
                sem_protocolo=todos[todos["protocolo"].isna()])
    saida = []
    for p in carregar_pedidos(base_dir, cad):
        ext = extrair(p)
        if llm and plano_b and precisa_llm(ext):
            ext = llm.extrair(p, ext)                      # plano B só quando o regex não entende
        d = decidir(p, ext, base)
        resultado, campos = None, []
        if leitura and precisa_conferir(d, escopo):
            lida = leitura.ler(p, ext)                     # a IA não vê o que as regras acharam
            if lida:
                resultado, campos = comparar(ext, lida, base)
        texto = rascunho(p, d)
        if llm:
            texto = llm.reescrever(p, d, texto, verificar_resposta)
        violacoes = verificar_resposta(texto, d)
        if violacoes:                                       # nunca deveria ocorrer com o template
            raise RuntimeError(f"{p['id_pedido']}: resposta viola a política: {violacoes}")
        # O arquivo vai no CSV também nos escalonamentos com pagamento identificado, para o
        # analista; na resposta ao solicitante ele nunca aparece.
        saida.append({
            "id_pedido": p["id_pedido"], "acao": d.acao, "protocolo": campo_protocolo(d),
            "arquivo": d.pagamento["arquivo"] if d.pagamento and d.acao in ("enviar", "escalar")
                       and d.pagamento.get("protocolo") else "",
            "justificativa": d.motivo, "resposta_rascunho": texto,
            # diagnóstico (vai para predicoes_detalhe.csv)
            "regra": d.regra, "confianca": d.confianca, "sinais": ";".join(d.sinais),
            "canal": p["canal"], "area": p["area_nome"], "fornecedor_texto": ext["fornecedor_texto"],
            "data_pedido": ext["data"], "mes_pedido": ext["mes"], "valor_pedido": ext["valor"],
            "extraido_por": ext["extraido_por"], "candidatos_sem_protocolo": candidatos_sem_protocolo(d),
            "conferencia_ia": resultado or "", "campos_divergentes": ";".join(campos),
            "revisao_humana": revisao_humana(d, resultado, campos),
        })
    return saida


def salvar(linhas, out: Path):
    """predicoes.csv (entregável, 6 colunas) e predicoes_detalhe.csv (com regra, confiança e sinais)."""
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "predicoes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
        w.writeheader(); w.writerows(linhas)
    pd.DataFrame(linhas).to_csv(out / "predicoes_detalhe.csv", index=False, encoding="utf-8")


def avaliar(linhas, gabarito: Path) -> pd.DataFrame:
    """Compara com o gabarito dos 200 pedidos de treino e imprime as métricas.

    A métrica principal é ENVIOS INDEVIDOS (o agente envia quando o gabarito não envia),
    porque é o erro mais grave segundo a política.
    """
    g = pd.read_csv(gabarito, dtype=str).fillna("")
    p = pd.DataFrame(linhas).set_index("id_pedido")
    m = g.merge(p.add_suffix("_pred"), left_on="id_pedido", right_index=True, how="left")
    m["ok_acao"] = m["acao"] == m["acao_pred"]
    m["ok_prot"] = (m["acao"] != "enviar") | (m["protocolo"] == m["protocolo_pred"])
    m["ok_arq"] = (m["acao"] != "enviar") | (m["arquivo"] == m["arquivo_pred"])
    for acao, gg in m.groupby("acao"):
        print(f"  campo protocolo idêntico ao gabarito em '{acao}': "
              f"{(gg.protocolo == gg.protocolo_pred.fillna('')).mean():.0%}")
    print(f"\nAcurácia da ação: {m.ok_acao.mean():.1%} ({m.ok_acao.sum()}/{len(m)})")
    print(f"Envios com protocolo certo: {(m.ok_acao & m.ok_prot)[m.acao == 'enviar'].mean():.1%}; "
          f"arquivo certo: {(m.ok_acao & m.ok_arq)[m.acao == 'enviar'].mean():.1%}")
    indevidos = m[(m.acao_pred == "enviar") & (m.acao != "enviar")]
    print(f"ENVIOS INDEVIDOS: {len(indevidos)}")
    print("\nMatriz de confusão (linhas = gabarito, colunas = agente):")
    print(pd.crosstab(m.acao, m.acao_pred, margins=True))
    print("\nAcerto por motivo do gabarito:")
    print(m.groupby("motivo").ok_acao.agg(["mean", "count"]).sort_values("mean").to_string())
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="data/raw/base_candidato", type=Path)
    ap.add_argument("--processed", default="data/processed", type=Path)
    ap.add_argument("--saida", default="output", type=Path)
    ap.add_argument("--conferir", action="store_true", help="a IA lê os pedidos do escopo ainda não lidos")
    ap.add_argument("--escopo", default="riscos", choices=["riscos", "todos"], help="pedidos que a IA confere")
    ap.add_argument("--llm", action="store_true", help="plano B: a IA lê os pedidos que o regex não entende")
    ap.add_argument("--llm-rascunhos", action="store_true", help="a IA reescreve as respostas de envio (custo maior)")
    ap.add_argument("--llm-limite", type=int, default=None, help="máximo de rascunhos reescritos (amostra)")
    ap.add_argument("--provedor", default="anthropic", choices=["anthropic", "ollama"],
                    help="anthropic (Claude pela API) ou ollama (modelo local gratuito)")
    ap.add_argument("--modelo", default=None, help="nome do modelo (padrão depende do provedor)")
    a = ap.parse_args()
    llm = None
    if a.llm or a.llm_rascunhos or a.conferir:
        from .llm import CamadaLLM
        llm = CamadaLLM(modelo=a.modelo, reescrever_rascunhos=a.llm_rascunhos,
                        limite_rascunhos=a.llm_limite, provedor=a.provedor)
    # Sem --conferir, usa as leituras guardadas em output/ia/ (modelo local): resultado igual em qualquer máquina.
    leitura = SegundaLeitura(llm.modelo if a.conferir else a.modelo or MODELO_LOCAL, llm if a.conferir else None)
    linhas = processar(a.base, a.processed, llm, leitura, a.escopo, plano_b=a.llm)
    salvar(linhas, a.saida)
    print("Ações:", dict(Counter(l["acao"] for l in linhas)))
    print("Extração:", dict(Counter(l["extraido_por"] for l in linhas)))
    print("Conferência da IA:", dict(Counter(l["conferencia_ia"] for l in linhas if l["conferencia_ia"])))
    print("Revisão humana:", dict(sorted(Counter(l["revisao_humana"][:1] for l in linhas if l["revisao_humana"]).items())))
    if llm:
        print(f"LLM ({llm.modelo}): {llm.uso}")
    m = avaliar(linhas, a.base / "treino" / "respostas_treino.csv")
    # Traz o gabarito do case: fica em data/processed/, fora do Git.
    m[~m.ok_acao | ~m.ok_prot].to_csv(a.processed / "erros_treino.csv", index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
