from pathlib import Path
import pandas as pd


DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sales_clean.csv"


def load_sales_data(csv_path: Path | str = DEFAULT_DATA_PATH) -> pd.DataFrame:
    """Carrega sales_clean.csv (separador ';' e decimal ',') e normaliza tipos."""
    path = Path(csv_path)
    df = pd.read_csv(path, sep=";", decimal=",", encoding="utf-8-sig")

    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce").fillna(0)
    df["preco_unitario"] = pd.to_numeric(df["preco_unitario"], errors="coerce").fillna(0.0)
    df["status_norm"] = df["status"].astype(str).str.strip().str.lower()
    df["receita"] = df["quantidade"] * df["preco_unitario"]
    df["ano_mes"] = df["data"].dt.to_period("M").astype(str)
    return df


def compute_summary_metrics(df: pd.DataFrame) -> dict:
    """Calcula as métricas principais sobre pedidos concluídos (e taxa de cancelamento geral)."""
    total_pedidos = len(df)
    concluidos = df[df["status_norm"] == "concluido"]
    cancelados = df[df["status_norm"] == "cancelado"]

    pedidos_concluidos = len(concluidos)
    receita_total = float(concluidos["receita"].sum())
    unidades_vendidas = int(concluidos["quantidade"].sum())
    clientes_unicos = int(concluidos["cliente_id"].nunique())
    ticket_medio = float(receita_total / pedidos_concluidos) if pedidos_concluidos else 0.0
    taxa_cancelamento = float((len(cancelados) / total_pedidos) * 100) if total_pedidos else 0.0

    return {
        "total_pedidos": total_pedidos,
        "pedidos_concluidos": pedidos_concluidos,
        "pedidos_cancelados": len(cancelados),
        "receita_total": receita_total,
        "ticket_medio": ticket_medio,
        "unidades_vendidas": unidades_vendidas,
        "clientes_unicos": clientes_unicos,
        "taxa_cancelamento": taxa_cancelamento,
    }


def monthly_revenue(df: pd.DataFrame, categoria: str | None = None) -> pd.DataFrame:
    """Agrupa receita mensal de pedidos concluídos, com filtro opcional de categoria."""
    concluidos = df[df["status_norm"] == "concluido"].copy()
    if categoria and categoria != "Todas":
        concluidos = concluidos[concluidos["categoria"] == categoria]

    grouped = (
        concluidos.groupby("ano_mes", as_index=False)
        .agg(
            receita=("receita", "sum"),
            pedidos=("pedido_id", "nunique"),
            unidades=("quantidade", "sum"),
        )
        .sort_values("ano_mes")
    )
    return grouped
