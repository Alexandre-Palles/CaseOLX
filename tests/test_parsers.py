"""Testes dos leitores com arquivos pequenos e sintéticos (não dependem da base real)."""
import openpyxl

from src.comprovantes.parsers import ler_excel, ler_txt, ler_xml, reparar_campos, LAYOUT_PONTO_VIRGULA, LAYOUT_PIPE


def test_txt_ponto_virgula_latin1_com_campos_colados(tmp_path):
    conteudo = (
        "protocolo;data;valor;favorecido;cnpj;centro_custo;forma;conta_destino;via\n"
        "PAG-2026-900001;08-jun-2026;R$ 20.000,10;Exemplo Transportes ME;11.111.111/0001-11;CC-COM-06;Transferência PIX;341/1111/22222-1;1\n"
        "PAG-2026-900002;09-jun-2026;R$ 1.000,20Modelo Materiais S.A.;22.222.222/0001-22;CC-COM-01;TED;341/1111/33333-2;1\n"
        "\n"
        "TOTAL;2;21000.30\n"
    )
    p = tmp_path / "a.txt"
    p.write_bytes(conteudo.encode("latin-1"))
    regs, defs = ler_txt(p)
    assert len(regs) == 2
    assert regs[1]["valor"] == "R$ 1.000,20" and regs[1]["favorecido"] == "Modelo Materiais S.A."
    codigos = {d["defeito"] for d in defs}
    assert {"encoding_latin1", "campos_colados", "linha_em_branco"} <= codigos
    assert "trailer_qtd_divergente" not in codigos


def test_txt_pipe_separador_duplicado(tmp_path):
    p = tmp_path / "b.txt"
    p.write_text("2026-07-02||Teste Produções EPP|33.333.333/0001-33|3000,30|PIX|CC-MKT-01|PAG-2026-900003|1|341/2222/44444-3\n"
                 "TOTAL|1|3000.30\n", encoding="utf-8")
    regs, defs = ler_txt(p)
    assert regs[0]["favorecido"] == "Teste Produções EPP"
    assert regs[0]["protocolo"] == "PAG-2026-900003"
    assert any(d["defeito"] == "separador_duplicado" for d in defs)


def test_txt_largura_fixa_e_linha_truncada(tmp_path):
    ok = "20261014000000040004877777777000177EXEMPLO SERVICOS LTDA                   CC-TEC-01 PAG2026900004 PIX1"
    assert len(ok) == 103
    truncada = ok[:60]
    p = tmp_path / "c.txt"
    p.write_text(ok + "\n" + truncada + "\n99999999TOTAL 000000002\n", encoding="utf-8")
    regs, defs = ler_txt(p)
    assert regs[0]["valor"] == 4000.48
    assert regs[0]["protocolo"] == "PAG2026900004"
    assert regs[0]["forma"] == "PIX" and regs[0]["via"] == "1"
    assert regs[1]["protocolo"] is None
    assert any(d["defeito"] == "largura_fixa_linha_truncada" for d in defs)


def test_reparar_campos_irreparavel():
    assert reparar_campos(["a", "b"], LAYOUT_PIPE)[0] is None
    assert reparar_campos(["x"] * 9, LAYOUT_PONTO_VIRGULA)[1] == ""


def test_xml_dois_layouts_ampersand_e_truncado(tmp_path):
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<comprovantes>
  <pagamento>
    <segundaVia emitidoEm="10/01/2026"/>
    <protocolo>PAG-2026-900005</protocolo>
    <dataPagamento>2026-01-07</dataPagamento>
    <valor moeda="BRL">R$ 5.000,50</valor>
    <tipo>Pix</tipo>
    <favorecido><nome>Fulano & Beltrano ME</nome><cnpj>44.444.444/0001-44</cnpj></favorecido>
    <contaDestino banco="001" agencia="3333" conta="55555-4"/>
    <centroCusto>CC-PRD-04</centroCusto>
  </pagamento>
  <Registro protocolo="PAG-2026-900006" data="26/02/26" vlr="6.000,60" forma="TED"><Fav cnpj="55.555.555/0001-55">Amostra Tecnologia EPP</Fav><CC>CC-RH-01<Conta b="237" a="4444" c="66666-5"/><Obs>x</Obs></Registro>
  <Registro protocolo="PAG-"""
    p = tmp_path / "d.xml"
    p.write_text(xml, encoding="utf-8")
    regs, defs = ler_xml(p)
    assert len(regs) == 2
    v1, v2 = regs
    assert v1["layout"] == "xml_v1" and v1["via"] == "2" and v1["emitido"] == "10/01/2026"
    assert v1["favorecido"] == "Fulano & Beltrano ME" and v1["conta_destino"] == "001/3333/55555-4"
    assert v2["layout"] == "xml_v2" and v2["centro_custo"] == "CC-RH-01" and v2["valor"] == "6.000,60"
    codigos = {d["defeito"] for d in defs}
    assert {"xml_arquivo_malformado", "xml_ampersand_nao_escapado", "xml_tag_nao_fechada"} <= codigos


def test_excel_cabecalho_deslocado_colunas_fora_de_ordem_e_total(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Mar-26"
    ws.append(["Relatório de pagamentos - março/2026"])
    ws.append(["Gerado pela Tesouraria"])
    ws.append([])
    ws.append(["Emissão", "Meio de pagamento", "C. Custo", "Dt. Pagamento", "CNPJ/CPF",
               "Dados bancários", "Valor (R$)", "Fornecedor", "ID"])
    ws.append(["2ª via", "pix", "CC-MKT-01", 46097, "66.666.666/0001-66", "260/5555/77777-6",
               "R$ 700,70", "Exemplo Soluções ME", "PAG-2026-900007"])
    ws.append([None, None, None, None, None, None, 700.70, None, "TOTAL"])
    aux = wb.create_sheet("aux")
    aux.append(["forma", "codigo"])
    p = tmp_path / "e.xlsx"
    wb.save(p)
    regs, defs = ler_excel(p)
    assert len(regs) == 1
    r = regs[0]
    assert r["protocolo"] == "PAG-2026-900007" and r["via"] == "2ª via" and r["valor"] == "R$ 700,70"
    codigos = {d["defeito"] for d in defs}
    assert {"excel_cabecalho_deslocado", "excel_linha_de_total"} <= codigos
