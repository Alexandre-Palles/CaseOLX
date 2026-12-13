# Dados de entrada

A base do case **não está no repositório**, como pede o enunciado. Extraia `base_candidato.zip` aqui dentro, em `data/raw/`:

```
data/
├── raw/base_candidato/    a base do case, sem alterações
│   ├── comprovantes/        xml/, txt/, excel/
│   ├── pedidos/             pedidos.csv, slack_export.json, emails/
│   ├── treino/              respostas_treino.csv
│   ├── centros_de_custo.xlsx
│   └── politica_atendimento.md
└── processed/             gerada por `python -m src.comprovantes.consolidar`
```

As duas pastas estão no `.gitignore`, para a base não ser publicada por engano.

[← Voltar ao README](../README.md#como-rodar)
