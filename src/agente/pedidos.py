"""Leitura unificada dos pedidos: CSV, exportação do Slack (JSON) e e-mails (.eml).

Os três canais viram o mesmo formato de pedido (dict), para que o resto do agente não
precise saber de onde o pedido veio. Horários são convertidos para o horário de Brasília,
porque "ontem" é calculado a partir de quando o pedido chegou.
"""
from __future__ import annotations

import csv
import datetime as dt
import email
import email.policy
import json
import re
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

from src.comprovantes.cadastro import Cadastro

TZ_BR = dt.timezone(dt.timedelta(hours=-3))


def _pedido(id_pedido, canal, nome, email_, area_declarada, texto, recebido, cad: Cadastro):
    """Monta o pedido no formato comum, já com a área do solicitante tirada do cadastro."""
    s = cad.solicitante(nome=nome, email=email_)
    return {
        "id_pedido": id_pedido, "canal": canal, "solicitante": nome, "email": email_,
        "texto": (texto or "").strip(), "recebido_em": recebido,
        # A área vem do cadastro (fonte de verdade); a declarada no pedido é só conferência.
        "area": s["area"] if s else None,
        "area_nome": s["area_nome"] if s else None,
        "area_declarada": area_declarada,
        "solicitante_cadastrado": s is not None,
    }


def ler_csv(path: Path, cad: Cadastro) -> list[dict]:
    """pedidos.csv: uma linha por pedido, com solicitante, e-mail, área e texto."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [_pedido(r["id_pedido"], "csv", r["solicitante"], r["email"], r["area"], r["texto"],
                        dt.datetime.strptime(r["data_hora"], "%Y-%m-%d %H:%M"), cad)
                for r in csv.DictReader(f)]


def ler_slack(path: Path, cad: Cadastro) -> list[dict]:
    """Exportação do Slack: o solicitante é identificado pelo ID do usuário; `ts` é epoch em UTC."""
    dados = json.loads(path.read_text(encoding="utf-8"))
    saida = []
    for m in dados["messages"]:
        s = cad.solicitante(slack_id=m.get("user")) or cad.solicitante(nome=m.get("user_name"))
        recebido = dt.datetime.fromtimestamp(float(m["ts"]), TZ_BR).replace(tzinfo=None)
        saida.append(_pedido(m["pedido_id"], "slack", m.get("user_name"), s["email"] if s else None,
                             None, m.get("text"), recebido, cad))
    return saida


def ler_eml(path: Path, cad: Cadastro) -> dict:
    """Um e-mail .eml: remetente pelo From, id do pedido pelo Message-ID (<ped-NNNN@...>)."""
    msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    nome, addr = parseaddr(msg["From"])
    corpo = msg.get_body(preferencelist=("plain",))
    texto = corpo.get_content() if corpo else ""
    mid = re.search(r"ped-(\d+)", msg.get("Message-ID", ""), re.I)
    id_pedido = f"PED-{mid[1]}" if mid else path.stem.upper()
    recebido = parsedate_to_datetime(msg["Date"]).astimezone(TZ_BR).replace(tzinfo=None)
    # Assinatura: última linha não vazia costuma ser a área.
    linhas = [l.strip() for l in texto.strip().splitlines() if l.strip()]
    area_decl = linhas[-1] if len(linhas) >= 2 else None
    p = _pedido(id_pedido, "email", nome, addr, area_decl, texto, recebido, cad)
    p["assunto"] = msg.get("Subject", "")
    return p


def carregar_pedidos(base: Path, cad: Cadastro) -> list[dict]:
    """Todos os pedidos dos três canais, ordenados pelo id."""
    pasta = base / "pedidos"
    pedidos = ler_csv(pasta / "pedidos.csv", cad) + ler_slack(pasta / "slack_export.json", cad)
    pedidos += [ler_eml(p, cad) for p in sorted((pasta / "emails").glob("*.eml"))]
    return sorted(pedidos, key=lambda p: p["id_pedido"])
