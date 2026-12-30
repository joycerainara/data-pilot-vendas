import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from dotenv import load_dotenv

from src.metrics import compute_summary_metrics, load_sales_data, monthly_revenue

load_dotenv()

st.set_page_config(page_title="Data Pilot — Vendas", layout="wide")

DATA_PATH = Path(__file__).resolve().parent / "data" / "sales_clean.csv"


def format_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def call_openrouter_with_tools(messages: list[dict], df: pd.DataFrame) -> str:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"

    if not api_key:
        return (
            "Configure `OPENROUTER_API_KEY` no arquivo `.env` para ativar o chat com o OpenRouter. "
            "Enquanto isso, as métricas do painel já estão calculadas em `src/metrics.py`."
        )

    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_sales_summary",
                "description": "Retorna receita total, pedidos concluídos, ticket médio, unidades, clientes únicos e taxa de cancelamento.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_revenue_by_category",
                "description": "Retorna receita e quantidade de pedidos concluídos por categoria.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
    ]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": messages,
        "tools": tools,
    }

    resp = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    choice = data["choices"][0]["message"]

    tool_calls = choice.get("tool_calls") or []
    if not tool_calls:
        return choice.get("content") or "Sem resposta do modelo."

    conversa = list(messages)
    conversa.append(choice)

    for call in tool_calls:
        name = call["function"]["name"]
        if name == "get_sales_summary":
            result = compute_summary_metrics(df)
        elif name == "get_revenue_by_category":
            concluidos = df[df["status_norm"] == "concluido"]
            result = (
                concluidos.groupby("categoria", as_index=False)["receita"]
                .sum()
                .sort_values("receita", ascending=False)
                .to_dict(orient="records")
            )
        else:
            result = {"error": f"Ferramenta desconhecida: {name}"}

        conversa.append(
            {
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, ensure_ascii=False),
            }
        )

    resp2 = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json={"model": model, "messages": conversa},
        timeout=60,
    )
    resp2.raise_for_status()
    return resp2.json()["choices"][0]["message"].get("content") or "Sem resposta final."


st.title("Data Pilot — Painel de Vendas")
st.caption("Streamlit + Plotly + Chat com chamadas de ferramentas via OpenRouter")

if not DATA_PATH.exists():
    st.error(f"Arquivo não encontrado: {DATA_PATH}")
    st.stop()

df = load_sales_data(DATA_PATH)
metrics = compute_summary_metrics(df)

col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Receita (Concluídos)", format_brl(metrics["receita_total"]))
col2.metric("Pedidos Concluídos", metrics["pedidos_concluidos"])
col3.metric("Ticket Médio", format_brl(metrics["ticket_medio"]))
col4.metric("Unidades Vendidas", metrics["unidades_vendidas"])
col5.metric("Clientes Únicos", metrics["clientes_unicos"])
col6.metric("Taxa Cancelamento", f"{metrics['taxa_cancelamento']:.1f}%")

categorias = ["Todas"] + sorted(df["categoria"].dropna().unique().tolist())
categoria_selecionada = st.selectbox("Filtrar por categoria", categorias)

serie_mensal = monthly_revenue(df, categoria_selecionada)
fig = px.bar(
    serie_mensal,
    x="ano_mes",
    y="receita",
    title=f"Receita mensal (pedidos concluídos) — {categoria_selecionada}",
    labels={"ano_mes": "Mês", "receita": "Receita (R$)"},
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Assistente de Dados (OpenRouter)")
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "system",
            "content": "Você é um analista de vendas. Use as ferramentas disponíveis sempre que precisarem de números exatos.",
        }
    ]

for msg in st.session_state.messages:
    if msg["role"] in ("user", "assistant") and msg.get("content"):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

pergunta = st.chat_input("Pergunte sobre receita, categorias ou cancelamentos...")
if pergunta:
    st.session_state.messages.append({"role": "user", "content": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        try:
            resposta = call_openrouter_with_tools(st.session_state.messages, df)
        except Exception as exc:
            resposta = f"Erro ao consultar o OpenRouter: {exc}"
        st.markdown(resposta)

    st.session_state.messages.append({"role": "assistant", "content": resposta})