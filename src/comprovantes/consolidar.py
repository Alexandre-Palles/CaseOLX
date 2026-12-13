"""Consolida os 175 arquivos numa tabela única de comprovantes + log de defeitos.

Etapas: ler cada arquivo (parsers) -> normalizar cada registro -> recuperar campos
faltantes cruzando cópias e a sequência de protocolos -> classificar duplicidades
-> escolher um registro canônico por protocolo (pagamentos.csv), que é o que o agente consulta.

Uso:
    python -m src.comprovantes.consolidar --base data/raw/base_candidato --saida data/processed
"""
from __future__ import annotations

import argparse
import bisect
import csv
from collections import Counter, defaultdict
from pathlib import Path

from . import normalize as N
from .cadastro import Cadastro, carregar_cadastro
from .parsers import ler_excel, ler_txt, ler_xml

COLUNAS = ["protocolo", "data", "valor", "favorecido", "favorecido_chave", "cnpj",
           "centro_custo", "cc_origem", "forma", "conta_destino", "tipo_destino", "via",
           "emitido", "arquivo", "origem", "layout", "ref", "defeitos"]


def normalizar_registro(raw: dict, cad: Cadastro) -> tuple[dict, list[str]]:
    """Normaliza um registro bruto e o liga ao cadastro.

    Devolve o registro limpo e a lista de códigos de defeito encontrados. Além de
    normalizar cada campo, identifica o fornecedor (para usar o nome oficial e o centro
    de custo padrão) e marca de onde veio o centro de custo em `cc_origem`.
    """
    d: list[str] = []
    r = {k: raw.get(k) for k in ("arquivo", "origem", "layout", "ref")}

    r["protocolo"], e = N.parse_protocolo(raw.get("protocolo")); d += e
    r["data"], e = N.parse_data(raw.get("data")); d += e
    r["valor"], e = N.parse_valor(raw.get("valor")); d += e
    r["forma"], e = N.parse_forma(raw.get("forma")); d += e
    r["via"], e = N.parse_via(raw.get("via")); d += e
    r["emitido"] = N.parse_data(raw.get("emitido"))[0] if raw.get("emitido") else None
    nome, e = N.limpar_nome(raw.get("favorecido")); d += e
    r["favorecido"] = nome
    r["cnpj"], e = N.parse_cnpj(raw.get("cnpj")); d += e

    # Fornecedor no cadastro: por CNPJ; se o CNPJ falta, tenta pelo nome.
    forn = cad.forn_por_cnpj.get(r["cnpj"]) if r["cnpj"] else None
    if forn is None and nome:
        cands = cad.forn_por_chave.get(N.nome_chave(nome), [])
        if len(cands) == 1:
            forn = cands[0]
            if not r["cnpj"]:
                r["cnpj"] = forn["cnpj"]
                d.append("cnpj_inferido_pelo_nome")
    if r["cnpj"] and forn is None:
        d.append("fornecedor_fora_do_cadastro")
    if forn and nome and N.nome_chave(nome) != forn["chave"]:
        d.append("favorecido_grafia_divergente")
    # Nome canônico do cadastro quando houver (o TXT fixo vem em maiúsculas sem acento).
    r["favorecido"] = forn["razao_social"] if forn else nome
    r["favorecido_chave"] = N.nome_chave(r["favorecido"])

    cc, e = N.parse_cc(raw.get("centro_custo"), cad.cc_validos); d += e
    r["cc_origem"] = "comprovante"
    if cc is None:
        # Política, regra 2: sem CC no comprovante, usa o CC padrão do fornecedor.
        if forn and forn["cc_padrao"]:
            cc, r["cc_origem"] = forn["cc_padrao"], "padrao_fornecedor"
        else:
            r["cc_origem"] = "desconhecido"
    r["centro_custo"] = cc

    r["conta_destino"], r["tipo_destino"] = N.conta_info(raw.get("conta_destino"))
    # Coerência: boleto deve ter código de barras; PIX/TED devem ter conta.
    if r["forma"] == "BOL" and r["tipo_destino"] == "conta" or \
       r["forma"] in ("PIX", "TED") and r["tipo_destino"] == "boleto":
        d.append("forma_incompativel_com_destino")
    r["defeitos"] = ";".join(d)
    return r, d


def consolidar(base: Path, cad: Cadastro | None = None):
    """Lê todos os arquivos da base e devolve (registros normalizados, log de defeitos)."""
    cad = cad or carregar_cadastro(base / "centros_de_custo.xlsx")
    pasta = base / "comprovantes"
    leitores = [("xml", "*.xml", ler_xml), ("txt", "*.txt", ler_txt), ("excel", "*.xlsx", ler_excel)]
    registros, defeitos = [], []
    for sub, padrao, leitor in leitores:
        for path in sorted((pasta / sub).glob(padrao)):
            brutos, defs = leitor(path)
            defeitos += defs
            for raw in brutos:
                r, d = normalizar_registro(raw, cad)
                registros.append(r)
                for cod in d:
                    defeitos.append({"arquivo": r["arquivo"], "ref": r["ref"], "defeito": cod,
                                     "detalhe": r["protocolo"] or ""})
    defeitos += recuperar_campos(registros)
    defeitos += marcar_duplicidades(registros)
    return registros, defeitos


def _anotar(r, codigo, defeitos, detalhe=""):
    """Registra o defeito no próprio registro e no log geral."""
    r["defeitos"] = ";".join(filter(None, [r["defeitos"], codigo]))
    defeitos.append({"arquivo": r["arquivo"], "ref": r["ref"], "defeito": codigo, "detalhe": detalhe})


def recuperar_campos(registros: list[dict]) -> list[dict]:
    """Preenche lacunas usando outras cópias do mesmo pagamento e a sequência de protocolos.

    1. Protocolo ausente: se existe outro registro com mesmo CNPJ+data+valor e protocolo, usa-o.
    2. Data/valor/CC ausentes: copia de outro registro com o mesmo protocolo (outra cópia/arquivo).
    3. Data ainda ausente: os protocolos são sequenciais no tempo; se o protocolo anterior e o
       seguinte com data conhecida caem no mesmo dia, a data é inferida.
    4. Data incoerente com a sequência: corrigida pelos vizinhos (ver o passo no código).
    Valor nunca é inferido: não há fonte confiável, e um valor inventado faria casar errado.
    """
    defeitos: list[dict] = []
    # 1. Protocolo ausente, recuperado por CNPJ + data + valor quando a combinação é única.
    por_chave = defaultdict(set)
    for r in registros:
        if r["protocolo"] and r["cnpj"] and r["data"] and r["valor"]:
            por_chave[(r["cnpj"], r["data"], r["valor"])].add(r["protocolo"])
    for r in registros:
        if not r["protocolo"] and r["cnpj"] and r["data"] and r["valor"]:
            prots = por_chave.get((r["cnpj"], r["data"], r["valor"]), set())
            if len(prots) == 1:
                r["protocolo"] = next(iter(prots))
                _anotar(r, "protocolo_recuperado_de_copia", defeitos, r["protocolo"])

    # 2. Campos copiados entre registros do mesmo protocolo, só quando as cópias concordam.
    por_prot = defaultdict(list)
    for r in registros:
        if r["protocolo"]:
            por_prot[r["protocolo"]].append(r)
    for rs in por_prot.values():
        if len(rs) < 2:
            continue
        for campo in ("data", "valor", "cnpj"):
            valores = {x[campo] for x in rs if x[campo]}
            if len(valores) == 1:
                v = next(iter(valores))
                for x in rs:
                    if not x[campo]:
                        x[campo] = v
                        _anotar(x, f"{campo}_recuperado_de_copia", defeitos, x["protocolo"])
        ccs = {x["centro_custo"] for x in rs if x["cc_origem"] == "comprovante" and x["centro_custo"]}
        if len(ccs) == 1:
            for x in rs:
                if x["cc_origem"] != "comprovante":
                    x["centro_custo"], x["cc_origem"] = next(iter(ccs)), "copia"
                    _anotar(x, "cc_recuperado_de_copia", defeitos, x["protocolo"])

    # 3. Data inferida pela sequência: busca binária pelos vizinhos com data conhecida.
    seq = sorted((int(r["protocolo"][-6:]), r["data"]) for r in registros if r["protocolo"] and r["data"])
    nums = [s[0] for s in seq]
    for r in registros:
        if r["protocolo"] and not r["data"]:
            n = int(r["protocolo"][-6:])
            i = bisect.bisect_left(nums, n)
            antes = seq[i - 1][1] if i > 0 else None
            depois = seq[i][1] if i < len(seq) else None
            if antes and antes == depois:
                r["data"] = antes
                _anotar(r, "data_inferida_pela_sequencia", defeitos, r["protocolo"])

    # 4. Data presente mas incoerente com a sequência (ex.: correção de dia/mês que gerou
    #    13/12 num protocolo de junho): se os vizinhos concordam entre si e a data diverge
    #    mais de 31 dias deles, vale a data dos vizinhos.
    datas_por_num = defaultdict(set)
    for r in registros:
        if r["protocolo"] and r["data"]:
            datas_por_num[int(r["protocolo"][-6:])].add(r["data"])
    nums = sorted(datas_por_num)
    pos = {n: i for i, n in enumerate(nums)}
    for r in registros:
        if not (r["protocolo"] and r["data"]):
            continue
        i = pos[int(r["protocolo"][-6:])]
        if i == 0 or i == len(nums) - 1:
            continue
        antes, depois = datas_por_num[nums[i - 1]], datas_por_num[nums[i + 1]]
        if len(antes) == 1 and antes == depois:
            vizinho = next(iter(antes))
            if abs((r["data"] - vizinho).days) > 31:
                _anotar(r, "data_incoerente_corrigida_pela_sequencia", defeitos,
                        f"{r['protocolo']}: {r['data']} -> {vizinho}")
                r["data"] = vizinho
    return defeitos


def marcar_duplicidades(registros: list[dict]) -> list[dict]:
    """Classifica registros com o mesmo protocolo: 2ª via, cópia idêntica ou conflito.

    Para a política (regra 3), todos são o MESMO pagamento: não geram ambiguidade.
    """
    por_prot = defaultdict(list)
    for r in registros:
        if r["protocolo"]:
            por_prot[r["protocolo"]].append(r)
    defeitos = []
    for prot, rs in por_prot.items():
        if len(rs) == 1:
            continue
        chaves = {(r["data"], r["valor"], r["cnpj"]) for r in rs}
        tipo = ("protocolo_com_segunda_via" if any(r["via"] == 2 for r in rs)
                else "protocolo_copia_identica" if len(chaves) == 1
                else "protocolo_conflitante")
        if len(chaves) > 1 and tipo == "protocolo_com_segunda_via":
            tipo = "protocolo_segunda_via_divergente"
        for r in rs:
            r["defeitos"] = ";".join(filter(None, [r["defeitos"], tipo]))
            defeitos.append({"arquivo": r["arquivo"], "ref": r["ref"], "defeito": tipo, "detalhe": prot})
    return defeitos


def escolher_canonicos(registros: list[dict]) -> list[dict]:
    """Um registro por protocolo (política, regra 3: entre vias, vale a mais recente).

    Ordem de preferência: 2ª via (emissão mais recente) > registro com menos defeitos de
    dados > ordem de leitura (XML, TXT, Excel; arquivos em ordem alfabética). Cópias idênticas
    não alteram o conteúdo, só qual arquivo é citado.
    """
    def chave(ir):
        # Menor chave vence: via maior, emissão mais recente, menos defeitos, lido antes.
        i, r = ir
        n_def = len([d for d in r["defeitos"].split(";") if d and not d.startswith("protocolo_")])
        return (-r["via"], -(r["emitido"].toordinal() if r["emitido"] else 0), n_def, i)

    por_prot = defaultdict(list)
    for i, r in enumerate(registros):
        if r["protocolo"]:
            por_prot[r["protocolo"]].append((i, r))
    canon = []
    for prot, rs in por_prot.items():
        _, r = min(rs, key=chave)
        r = dict(r, n_registros=len(rs), arquivos=" | ".join(sorted({x["arquivo"] for _, x in rs})))
        canon.append(r)
    return canon


def salvar(registros, defeitos, saida: Path):
    """Grava pagamentos.csv (1 por protocolo), comprovantes.csv (todos) e defeitos.csv."""
    saida.mkdir(parents=True, exist_ok=True)
    with open(saida / "pagamentos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS + ["n_registros", "arquivos"], extrasaction="ignore")
        w.writeheader()
        w.writerows(escolher_canonicos(registros))
    with open(saida / "comprovantes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore")
        w.writeheader()
        w.writerows(registros)
    with open(saida / "defeitos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["arquivo", "ref", "defeito", "detalhe"])
        w.writeheader()
        w.writerows(defeitos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="data/raw/base_candidato", type=Path)
    ap.add_argument("--saida", default="data/processed", type=Path)
    a = ap.parse_args()
    registros, defeitos = consolidar(a.base)
    salvar(registros, defeitos, a.saida)
    print(f"{len(registros)} registros lidos; {len({r['protocolo'] for r in registros if r['protocolo']})} protocolos distintos")
    for k, v in Counter(r["origem"] for r in registros).items():
        print(f"  {k}: {v}")
    print("Defeitos:")
    for k, v in Counter(d["defeito"] for d in defeitos).most_common():
        print(f"  {k:40s} {v}")


if __name__ == "__main__":
    main()
