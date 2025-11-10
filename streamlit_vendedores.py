# -------------------------------------------------------------
# Streamlit - Dashboard de Vendedores para CSV
# -------------------------------------------------------------
# Ejecuta:
#   streamlit run streamlit_vendedores.py

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

st.set_page_config(page_title="Dashboard de Vendedores", layout="wide")
st.title("🛒 Dashboard de Vendedores")
st.caption(
    "**José Alejandro Zavala Manjarrez - A01742646**"
)
st.caption(
    "Tabla filtrable por **Región**, resumen por región, gráficas de **Unidades** y **Ventas Totales**, "
    "**pasteles por Región y Vendedor** (con letra más pequeña), y **detalle de Vendedor**."
)

# -------------------- Utilidades --------------------
def _norm(s: str) -> str:
    s = str(s).strip().lower()
    rep = {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ü":"u","ñ":"n"}
    for a,b in rep.items():
        s = s.replace(a,b)
    return s

def _by_alias(df, aliases):
    lower = {_norm(c): c for c in df.columns}
    for a in aliases:
        if a in lower:
            return lower[a]
    return None

def _auto_choose_vendor(df, region_col):
    """Intento heurístico si no se encuentra 'Vendedor' por alias."""
    # Candidatas: columnas tipo texto distintas de región y que no parezcan ID
    candidatas = []
    for c in df.columns:
        if c == region_col:
            continue
        if df[c].dtype == "object":
            if "id" not in _norm(c) and "region" not in _norm(c):
                candidatas.append(c)
    if candidatas:
        # Escogemos la de mayor número de valores únicos (suele ser el nombre)
        return max(candidatas, key=lambda x: df[x].nunique(dropna=True))
    return None

def cargar_csv(uploaded):
    if uploaded is None:
        st.warning("Por favor sube el archivo **vendedores.csv** en la barra lateral.")
        st.stop()
    try:
        return pd.read_csv(uploaded, encoding="utf-8")
    except Exception:
        # último intento sin encoding
        return pd.read_csv(uploaded)

def estandariza_columnas(df):
    """
    Detecta columnas por alias (sin mapeo manual).
    Alias aceptados:
      - Vendedor: vendedor, nombre, asesor, seller
      - Región  : region, zona, area
      - Unidades: unidades vendidas, unidades, qty, cantidad
      - Ventas  : ventas totales, ventas, total, monto, importe
      - Precio  : precio, precio unitario, pu (solo para estimar ventas si faltan)
    """
    col_region   = _by_alias(df, ["region","zona","area"])
    col_unidades = _by_alias(df, ["unidades vendidas","unidades","qty","cantidad"])
    col_ventas   = _by_alias(df, ["ventas totales","ventas","total","monto","importe"])
    col_vendedor = _by_alias(df, ["vendedor","nombre","asesor","seller"])
    col_precio   = _by_alias(df, ["precio","precio unitario","pu"])

    # Si no hallamos vendedor por alias, intentamos heurística
    if col_vendedor is None and col_region is not None:
        col_vendedor = _auto_choose_vendor(df, col_region)

    # Si faltan críticas, informamos claramente
    faltan = []
    if col_vendedor is None: faltan.append("Vendedor")
    if col_region   is None: faltan.append("Región")
    if col_unidades is None: faltan.append("Unidades Vendidas")
    if col_ventas   is None and col_precio is None:
        # A falta de Ventas y Precio, aún podemos continuar usando Unidades como proxy
        pass

    if col_vendedor is None or col_region is None or col_unidades is None:
        st.error(
            "Faltan columnas requeridas: " + ", ".join(faltan) + ".\n\n"
            "Sugerencia: renombra tus encabezados a **Vendedor, Región, Unidades Vendidas, Ventas Totales** "
            "o usa nombres equivalentes (ej. 'zona', 'cantidad', 'monto')."
        )
        st.stop()

    df2 = df.copy()

    # Si no hay ventas pero sí precio y unidades, estimamos ventas = precio * unidades
    if col_ventas is None and col_precio is not None:
        df2["Ventas Totales__tmp"] = pd.to_numeric(df2[col_precio], errors="coerce") * pd.to_numeric(df2[col_unidades], errors="coerce")
        col_ventas = "Ventas Totales__tmp"

    # Renombramos a estándar
    rename = {
        col_vendedor: "Vendedor",
        col_region:   "Región",
        col_unidades: "Unidades Vendidas",
    }
    if col_ventas is not None:
        rename[col_ventas] = "Ventas Totales"

    df2 = df2.rename(columns=rename)

    # Asegurar tipos numéricos
    for c in ["Unidades Vendidas", "Ventas Totales"]:
        if c in df2.columns:
            df2[c] = pd.to_numeric(df2[c], errors="coerce")

    # Si sigue sin Ventas Totales, usamos Unidades como proxy para que las gráficas funcionen
    if "Ventas Totales" not in df2.columns:
        df2["Ventas Totales"] = df2["Unidades Vendidas"]

    return df2

# -------------------- Carga de datos --------------------
with st.sidebar:
    st.header("📂 Archivo de datos (.csv)")
    up = st.file_uploader("Sube **vendedores.csv**", type=["csv"])

df_raw = cargar_csv(up)
df = estandariza_columnas(df_raw)

# -------------------- Filtros --------------------
st.sidebar.header("🔎 Filtros")
regiones = sorted(df["Región"].dropna().unique().tolist())
sel_regiones = st.sidebar.multiselect("Filtrar por **Región**", regiones, default=regiones)
df_f = df[df["Región"].isin(sel_regiones)].copy()

# -------------------- Tabla filtrada + % sobre total --------------------
st.subheader("📋 Tabla filtrada por Región")
if len(df_f) == 0:
    st.info("No hay registros con el filtro actual.")
else:
    total_filtrado = df_f["Ventas Totales"].sum()
    if total_filtrado > 0:
        df_f["PORCENTAJE DE VENTAS"] = (df_f["Ventas Totales"] / total_filtrado).round(4)
    st.dataframe(df_f, use_container_width=True)
    st.download_button(
        "⬇️ Descargar CSV filtrado",
        df_f.to_csv(index=False).encode("utf-8"),
        file_name="vendedores_filtrado.csv",
        mime="text/csv",
    )

# -------------------- Resumen por Región --------------------
st.subheader("📑 Resumen por Región")
resumen_region = (
    df_f.groupby("Región", as_index=False)
        .agg({
            "Unidades Vendidas": "sum",
            "Ventas Totales": "sum",
            "Vendedor": pd.Series.nunique
        })
        .rename(columns={"Vendedor": "# Vendedores distintos"})
        .sort_values("Ventas Totales", ascending=False)
)
# Agregar # Registros
resumen_region["# Registros"] = df_f.groupby("Región")["Región"].count().reindex(resumen_region["Región"]).values
st.dataframe(resumen_region, use_container_width=True)

st.markdown("---")

# -------------------- Gráficas (barras) --------------------
col1, col2 = st.columns(2)

with col1:
    st.markdown("### 📦 Unidades Vendidas por Región")
    datos1 = df_f.groupby("Región", as_index=False)["Unidades Vendidas"].sum()
    fig1, ax1 = plt.subplots()
    ax1.bar(datos1["Región"], datos1["Unidades Vendidas"])
    ax1.set_xlabel("Región"); ax1.set_ylabel("Unidades Vendidas")
    plt.xticks(rotation=45, ha="right")
    st.pyplot(fig1)

with col2:
    st.markdown("### 💵 Ventas Totales por Región")
    datos2 = df_f.groupby("Región", as_index=False)["Ventas Totales"].sum()
    fig2, ax2 = plt.subplots()
    ax2.bar(datos2["Región"], datos2["Ventas Totales"])
    ax2.set_xlabel("Región"); ax2.set_ylabel("Ventas Totales")
    plt.xticks(rotation=45, ha="right")
    st.pyplot(fig2)

# -------------------- Pasteles --------------------
st.markdown("### 🥧 Distribución porcentual de Ventas por **Región**")
ventas_region = df_f.groupby("Región", as_index=False)["Ventas Totales"].sum()
if len(ventas_region) > 0 and ventas_region["Ventas Totales"].sum() > 0:
    figR, axR = plt.subplots()
    wedges, texts, autotexts = axR.pie(
        ventas_region["Ventas Totales"],
        labels=ventas_region["Región"],
        autopct=lambda p: f"{p:.1f}%",
        startangle=90
    )
    for t in texts + autotexts: t.set_fontsize(8)  # letra pequeña
    axR.axis("equal")
    st.pyplot(figR)
else:
    st.info("No hay datos para graficar por región.")

# --- Gráfica de pastel por Vendedor ---
st.markdown("### 🥧 Distribución porcentual de Ventas por **Vendedor**")

ventas_vend = (
    df_f.groupby("Vendedor", as_index=False)["Ventas Totales"]
    .sum()
    .sort_values("Ventas Totales", ascending=False)
)

if len(ventas_vend) > 0 and ventas_vend["Ventas Totales"].sum() > 0:
    fig3, ax3 = plt.subplots(figsize=(8, 8))

    # 🔹 Generar paleta variada sin repetición adyacente
    np.random.seed(42)
    colores = plt.cm.tab20b(np.linspace(0, 1, len(ventas_vend)*2))
    np.random.shuffle(colores)
    colores = colores[:len(ventas_vend)]

    # 🔹 Erick David en gris
    if "Erick David" in ventas_vend["Vendedor"].values:
        idx_erick = ventas_vend.index[ventas_vend["Vendedor"] == "Erick David"][0]
        colores[idx_erick] = [0.6, 0.6, 0.6, 1]  # gris claro

    wedges, texts, autotexts = ax3.pie(
        ventas_vend["Ventas Totales"],
        colors=colores,
        labels=None,
        autopct=lambda p: f"{p:.1f}%",
        startangle=90,
        pctdistance=0.95  # más interno
    )

    # 🔹 Porcentajes (más grandes, dentro del pastel)
    for t in autotexts:
        t.set_fontsize(3.5)
        t.set_color("black")

    # 🔹 Etiquetas radiales (nombres fuera del pastel)
    for i, wedge in enumerate(wedges):
        ang = (wedge.theta2 + wedge.theta1) / 2.0
        x = np.cos(np.deg2rad(ang))
        y = np.sin(np.deg2rad(ang))

        # alejamos los nombres un poco más → 1.13 en vez de 1.07
        ax3.text(
            1.13 * x, 1.13 * y,
            ventas_vend["Vendedor"].iloc[i],
            ha="center", va="center",
            rotation=ang, rotation_mode="anchor",
            fontsize=4
        )

    ax3.axis("equal")
    st.pyplot(fig3)
else:
    st.info("No hay datos para graficar por vendedor.")

# -------------------- Detalle de vendedor --------------------
st.subheader("👤 Detalle de Vendedor Específico")
vendedores = df_f["Vendedor"].dropna().unique().tolist()
if len(vendedores) > 0:
    vendedor_sel = st.selectbox("Selecciona un vendedor", vendedores)
    df_v = df_f[df_f["Vendedor"] == vendedor_sel].copy()

    c1, c2, c3 = st.columns(3)
    c1.metric("Unidades Vendidas", int(df_v["Unidades Vendidas"].sum()))
    c2.metric("Ventas Totales", f"{df_v['Ventas Totales'].sum():,.2f}")
    c3.metric("Registros", len(df_v))

    st.write("**Registros del vendedor seleccionado:**")
    st.dataframe(df_v, use_container_width=True)
else:
    st.info("No hay vendedores disponibles con el filtro actual.")