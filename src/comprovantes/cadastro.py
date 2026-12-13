"""Leitura de centros_de_custo.xlsx (centros de custo, fornecedores, solicitantes)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

from .normalize import fix_mojibake, nome_chave, parse_cnpj, strip_accents


def _area(v: str) -> str:
    """Área canônica sem acento, para comparar 'Jurídico' com 'Juridico'."""
    return strip_accents(str(v)).strip().lower()


@dataclass
class Cadastro:
    """Dados de referência da política: quem é dono de cada centro de custo, os
    fornecedores (com o centro de custo padrão) e os solicitantes (com sua área).

    É a única fonte da área do solicitante: o agente nunca confia na área citada no pedido.
    """
    cc_area: dict[str, str] = field(default_factory=dict)          # CC -> área dona (canônica)
    cc_restrito: dict[str, bool] = field(default_factory=dict)
    area_nome: dict[str, str] = field(default_factory=dict)        # canônica -> nome exibido
    forn_por_cnpj: dict[str, dict] = field(default_factory=dict)
    forn_por_chave: dict[str, list[dict]] = field(default_factory=dict)
    solicitantes: list[dict] = field(default_factory=list)

    @property
    def cc_validos(self) -> set[str]:
        return set(self.cc_area)

    def solicitante(self, nome=None, email=None, slack_id=None) -> dict | None:
        """Localiza o solicitante pelo identificador do canal (Slack ID ou e-mail) ou, por último, pelo nome."""
        for s in self.solicitantes:
            if slack_id and s["id_slack"] == slack_id:
                return s
            if email and s["email"].lower() == str(email).strip().lower():
                return s
        if nome:
            k = nome_chave(nome)
            for s in self.solicitantes:
                if nome_chave(s["nome"]) == k:
                    return s
        return None


def carregar_cadastro(path: Path) -> Cadastro:
    """Lê as abas centros_de_custo, fornecedores e solicitantes de centros_de_custo.xlsx."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    c = Cadastro()

    def linhas(nome):
        rows = list(wb[nome].iter_rows(values_only=True))
        cab = [str(h).strip().lower() for h in rows[0]]
        return [dict(zip(cab, r)) for r in rows[1:] if any(v is not None for v in r)]

    for r in linhas("centros_de_custo"):
        cc = str(r["codigo"]).strip().upper()
        area = fix_mojibake(str(r["area_dona"]))[0].strip()
        c.cc_area[cc] = _area(area)
        c.area_nome[_area(area)] = area
        c.cc_restrito[cc] = str(r.get("restrito") or "").strip().lower().startswith("sim")
    for r in linhas("fornecedores"):
        cnpj, _ = parse_cnpj(r["cnpj"])
        f = {"razao_social": fix_mojibake(str(r["razao_social"]))[0].strip(), "cnpj": cnpj,
             "cc_padrao": str(r["centro_custo_padrao"] or "").strip().upper() or None}
        f["chave"] = nome_chave(f["razao_social"])
        if cnpj:
            c.forn_por_cnpj[cnpj] = f
        c.forn_por_chave.setdefault(f["chave"], []).append(f)
    for r in linhas("solicitantes"):
        area = fix_mojibake(str(r["area"]))[0].strip()
        c.solicitantes.append({"nome": fix_mojibake(str(r["nome"]))[0].strip(),
                               "email": str(r["email"]).strip(), "area": _area(area),
                               "area_nome": area, "id_slack": str(r["id_slack"]).strip()})
        c.area_nome.setdefault(_area(area), area)
    wb.close()
    return c
