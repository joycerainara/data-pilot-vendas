# Data Pilot — Vendas

Painel interativo em **Streamlit** com gráficos **Plotly**, funções de métricas isoladas em `src/metrics.py` e assistente em chat com chamadas de ferramentas via **OpenRouter**.

## Estrutura do projeto

```text
data-pilot-vendas/
├── data/
│   ├── sales.csv
│   └── sales_clean.csv
├── src/
│   └── metrics.py
├── .env.example
├── .gitignore
├── app.py
├── README.md
└── requirements.txt