"""Etapas 4 e 5: a resposta respeita a regra 4 (dados bancários mascarados) e o guarda-corpo bloqueia vazamentos."""
from apoio import pedido, rodar
from src.agente.respostas import campo_protocolo, candidatos_sem_protocolo, mascarar_destino, rascunho, verificar_resposta


def test_mascara_conta_e_boleto():
    assert mascarar_destino("341/1234/56789-0", "conta") == "conta final 7890"
    assert mascarar_destino("BOL:1234567890", "boleto") == "código de barras omitido"


def test_rascunho_enviar_respeita_regra4(base):
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    texto = rascunho(pedido("x"), d)
    assert verificar_resposta(texto, d) == []
    assert "56789" not in texto and "final 7890" in texto and "R$ 1.000,00" in texto


def test_guarda_corpo_reprova_conta_completa(base):
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    assert "dado_bancario_exposto" in verificar_resposta("Conta 341/1234/56789-0", d)


def test_texto_sem_ponto_duplo_nem_boleto_repetido(base):
    d = rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços Ltda de março.")
    d.fornecedor = "Granito Logística S.A."
    assert "Granito Logística S.A.\n" in rascunho(pedido("x"), d)
    d = rodar(base, "Preciso do comprovante da Alfa Serviços Ltda (1.000,00) para a prestação de contas.")
    d.pagamento = dict(d.pagamento, forma="BOL", tipo_destino="boleto", conta_destino="BOL:123")
    assert "Forma: boleto, código de barras omitido." in rascunho(pedido("x"), d)


def test_candidato_sem_protocolo_nao_aparece_na_coluna_protocolo(base):
    d = rodar(base, "Preciso do comprovante do pagamento da Alfa Serviços Ltda de março.")
    d.candidatos = [dict(d.candidatos[0]), dict(d.candidatos[1], protocolo=None)]
    assert campo_protocolo(d) == "PAG-2026-000001"
    assert candidatos_sem_protocolo(d) == "a.xml!r"
