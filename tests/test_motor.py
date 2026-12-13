"""Etapas 2 e 3: buscar e decidir. Um teste por regra da política e os casos de nome abreviado ou parecido."""
import datetime as dt

from apoio import pedido, rodar
from src.agente.extracao import extrair
from src.agente.motor import _so_erro_de_digitacao, _trecho_parecido, decidir, nome_abreviado_de
from src.agente.respostas import campo_protocolo, rascunho, verificar_resposta


def test_enviar_pagamento_unico_area_dona(base):
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    assert d.acao == "enviar" and d.pagamento["protocolo"] == "PAG-2026-000001"


def test_regra1_folha_bloqueada_para_outras_areas(base):
    texto = "Oi, preciso do comprovante do pagamento da folha de julho, no valor de 1.292.830,71."
    assert rodar(base, texto, area="marketing").acao == "escalar"
    assert rodar(base, texto, area="rh").acao == "enviar"
    assert rodar(base, texto, area="financas").acao == "enviar"


def test_regra2_area_diferente_escala(base):
    d = rodar(base, "Preciso do comprovante da Beta Sistemas S.A. (4.000,00) para a prestação de contas.")
    assert d.acao == "escalar" and d.regra == "regra_2"
    assert campo_protocolo(d) == "PAG-2026-000004"            # vai para o analista, não para o solicitante
    assert "PAG-2026-000004" not in rascunho(pedido("x"), d)


def test_regra3_dois_pagamentos_no_mes_pergunta(base):
    d = rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços Ltda de março.")
    assert d.acao == "pedir_informacao" and d.regra == "regra_3"
    assert campo_protocolo(d) == "PAG-2026-000001 | PAG-2026-000002"


def test_regra3_segunda_via_conta_como_um_pagamento(base):
    d = rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços ME de maio.")
    assert d.acao == "enviar" and "2ª via" in d.motivo


def test_regra5_sem_correspondencia_escala(base):
    assert rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços Ltda de setembro, no valor de 9,99.").acao == "escalar"
    assert rodar(base, "Podem enviar o comprovante do pagamento para a Zênite Construções? Foi em outubro.").acao == "escalar"


def test_regra5_comprovante_sem_valor_nao_e_aproximado(base):
    # PAG-2026-000006 não tem valor: não pode "casar" com o valor pedido.
    d = rodar(base, "Pessoal, consegue o comprovante daquele pagamento de 4.000,00 pra Beta Sistemas S.A.?", area="tech")
    assert d.acao == "enviar" and d.pagamento["protocolo"] == "PAG-2026-000004"


def test_regra6_so_fornecedor_pergunta(base):
    d = rodar(base, "Podem me mandar o comprovante da Alfa Serviços Ltda?")
    assert d.acao == "pedir_informacao" and d.regra == "regra_6"


def test_nome_com_erro_de_grafia(base):
    d = rodar(base, "Preciso do comprovante da Alfa Servisos Ltda (1.000,00) para a prestação de contas.")
    assert d.acao == "enviar" and any(s.startswith("nome_aproximado") for s in d.sinais)


def test_envio_via_llm_vai_para_revisao(base):
    p = pedido("Oi! Recibo do que pagamos à Alfa Serviços Ltda, mil reais em 10 do 3?")
    ext = dict(extrair(p), fornecedor_texto="Alfa Serviços Ltda", data=dt.date(2026, 3, 10), extraido_por="llm")
    d = decidir(p, ext, base)
    assert d.acao == "enviar" and "extraido_por_llm" in d.sinais and d.confianca < 1


# ------------------------------------------------------------------ o que nunca sai sem conferência humana
def test_registro_sem_protocolo_escala_e_a_resposta_sai(base):
    base.df.loc[0, "protocolo"] = None                        # PAG-2026-000001 com o protocolo ilegível
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    assert d.acao == "escalar" and "sem_protocolo" in d.sinais
    assert verificar_resposta(rascunho(pedido("x"), d), d) == []


def test_folha_sem_protocolo_escala_mesmo_para_rh(base):
    base.folha = base.folha.assign(protocolo=None)
    d = rodar(base, "Oi, preciso do comprovante do pagamento da folha de julho, no valor de 1.292.830,71.", area="rh")
    assert d.acao == "escalar" and "sem_protocolo" in d.sinais


def test_valor_que_nao_pode_ser_lido_escala(base):
    # Só há um pagamento da Alfa ME em maio (R$ 3.000,00), mas o pedido cita outro valor, sem centavos.
    d = rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços ME de maio. Foi R$ 9000")
    assert d.acao == "escalar" and "valor_nao_lido" in d.sinais


# ------------------------------------------------------------------ nomes abreviados
def test_nome_abreviado_em_qualquer_posicao():
    for curto, razao in [("NuvemBR", "NUVEMBR SERVICOS DE NUVEM LTDA"),                  # começo
                         ("Horizonte", "MIDIA HORIZONTE S A"),                           # meio
                         ("Alfa Software", "LICENCAS ALFA SOFTWARE S A"),
                         ("Almeida e Prado", "ESCRITORIO ALMEIDA & PRADO ADVOGADOS"),    # "e" por "&"
                         ("Fontes Materiais", "FONTES & SOUZA MATERIAIS LTDA"),          # palavra pulada
                         ("Estrela Repres.", "ESTRELA REPRESENTACOES EPP")]:             # palavra com ponto
        assert nome_abreviado_de(curto, razao), curto


def test_nome_abreviado_nao_aproxima_fornecedor_diferente():
    for curto, razao in [("Faro", "FAROIS MANUTENCAO LTDA"),            # pedaço de palavra não vale
                         ("Coral Suprimentos", "CERRADO SUPRIMENTOS"),
                         ("Materiais Fontes", "FONTES & SOUZA MATERIAIS LTDA"),          # fora de ordem
                         ("&", "ALMEIDA & PRADO LTDA")]:
        assert not nome_abreviado_de(curto, razao), curto


def test_nome_do_meio_envia_com_sinal_e_respeita_permissao(base):
    texto = "Preciso do comprovante da Horizonte (500,00) para a prestação de contas."
    d = rodar(base, texto)
    assert d.acao == "enviar" and d.pagamento["protocolo"] == "PAG-2026-000007" and "nome_incompleto" in d.sinais
    assert rodar(base, texto, area="tech").acao == "escalar"                    # abreviar não dá permissão


def test_nome_abreviado_ambiguo_pergunta(base):
    d = rodar(base, "Preciso do comprovante do pagamento da Horizonte de junho.")   # dois fornecedores
    assert d.acao == "pedir_informacao" and len(d.candidatos) == 2


def test_nome_abreviado_com_erro_de_grafia(base):
    d = rodar(base, "Preciso do comprovante da Horizomte (500,00) para a prestação de contas.")
    assert d.acao == "enviar" and d.pagamento["protocolo"] == "PAG-2026-000007"


def test_nome_completo_inexistente_nao_vira_outro(base):
    # "Horizonte Ltda" tem sufixo, então é um nome completo: não existe, escala (regra 5).
    assert rodar(base, "Preciso do comprovante da Horizonte Ltda (500,00) para a prestação de contas.").acao == "escalar"


def test_trecho_parecido_exige_todas_as_palavras():
    assert _trecho_parecido("HORIZOMTE", "MIDIA HORIZONTE S A")
    assert not _trecho_parecido("MARUJO LOGISTICA", "ARAUJO LOGISTICA ME")        # erro achado ao comparar versões
    assert not _trecho_parecido("FARO", "FAROL MIDIA LTDA")                         # nome curto: 1 letra já é outro
    assert not _trecho_parecido("DUNA TRANSPORTES", "TUPA TRANSPORTES")


def test_fornecedor_parecido_nao_e_erro_de_grafia():
    for pedido_, oficial in [("OASIS COMERCIO", "CAIS COMERCIO"), ("TUFAO TRANSPORTES", "TUPA TRANSPORTES")]:
        assert not _so_erro_de_digitacao(pedido_.split(), oficial.split())       # pares reais da base
    for errado in ("AMBR", "AMABR", "AMBARR", "AMBER"):                          # falta, inversão, sobra, troca
        assert _so_erro_de_digitacao([errado], ["AMBAR"])


def test_comprovante_sem_sufixo_nao_esconde_o_fornecedor_completo(base):
    # A base tem "Gama Obras" (sem sufixo) e "Gama Obras Ltda": pedir "Gama Obras" enxerga os dois.
    d = rodar(base, "Preciso do comprovante da Gama Obras (910,00) para a prestação de contas.")
    assert d.acao == "enviar" and d.pagamento["protocolo"] == "PAG-2026-000010"
