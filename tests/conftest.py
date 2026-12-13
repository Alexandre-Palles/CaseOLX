"""Fixture compartilhada: uma base pequena, montada à mão, com um caso para cada regra."""
import pandas as pd
import pytest

from src.comprovantes.cadastro import Cadastro
from src.agente.motor import Base


@pytest.fixture
def base():
    cad = Cadastro(
        cc_area={"CC-MKT-01": "marketing", "CC-TEC-01": "tech", "CC-RH-02": "rh"},
        area_nome={"marketing": "Marketing", "tech": "Tech", "rh": "RH", "financas": "Finanças"},
    )
    linhas = [
        # protocolo, data, valor, favorecido, chave, cc, via, n_registros
        ("PAG-2026-000001", "2026-03-10", "1000.00", "Alfa Serviços Ltda", "ALFA SERVICOS LTDA", "CC-MKT-01", "1", "1"),
        ("PAG-2026-000002", "2026-03-20", "2000.00", "Alfa Serviços Ltda", "ALFA SERVICOS LTDA", "CC-MKT-01", "1", "1"),
        ("PAG-2026-000003", "2026-05-05", "3000.00", "Alfa Serviços ME", "ALFA SERVICOS ME", "CC-MKT-01", "2", "2"),
        ("PAG-2026-000004", "2026-04-01", "4000.00", "Beta Sistemas S.A.", "BETA SISTEMAS S A", "CC-TEC-01", "1", "1"),
        ("PAG-2026-000005", "2026-07-05", "1292830.71", "Folha de pagamento", "FOLHA DE PAGAMENTO", "CC-RH-02", "1", "1"),
        ("PAG-2026-000006", "2026-04-02", None, "Beta Sistemas S.A.", "BETA SISTEMAS S A", "CC-TEC-01", "1", "1"),
        ("PAG-2026-000007", "2026-06-10", "500.00", "Mídia Horizonte S.A.", "MIDIA HORIZONTE S A", "CC-MKT-01", "1", "1"),
        ("PAG-2026-000008", "2026-06-15", "700.00", "Novo Horizonte ME", "NOVO HORIZONTE ME", "CC-MKT-01", "1", "1"),
        ("PAG-2026-000009", "2026-08-03", "900.00", "Gama Obras", "GAMA OBRAS", "CC-MKT-01", "1", "1"),
        ("PAG-2026-000010", "2026-08-09", "910.00", "Gama Obras Ltda", "GAMA OBRAS LTDA", "CC-MKT-01", "1", "1"),
    ]
    cols = ["protocolo", "data", "valor", "favorecido", "favorecido_chave", "centro_custo", "via", "n_registros"]
    df = pd.DataFrame(linhas, columns=cols).assign(
        arquivo="a.xml", ref="r", cc_origem="comprovante", defeitos="", forma="PIX",
        conta_destino="341/1234/56789-0", tipo_destino="conta")
    return Base(df, cad)
