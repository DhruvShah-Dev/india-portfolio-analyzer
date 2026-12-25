"""Router: groups the pages into two sections. Page files live in views/, not pages/: Streamlit auto-loads a pages/ folder and would show its own menu."""
import streamlit as st

import common as K  # noqa: F401  (sets sys.path for the ipa package)

st.set_page_config(page_title="India Portfolio", page_icon="📈", layout="wide")
P = lambda f, title, icon, url=None, **kw: st.Page(f"views/{f}", title=title, icon=f":material/{icon}:", url_path=url, **kw)
pg = st.navigation({
    "My portfolio": [P("0_Portfolio.py", "Portfolio", "account_balance_wallet", default=True), P("1_Risk.py", "Risk", "shield", "Risk"),
                     P("2_Forecast.py", "Forecast", "show_chart", "Forecast"), P("3_Optimize.py", "Optimize", "tune", "Optimize")],
    "Market & models": [P("4_Screener.py", "Screener", "filter_list", "Screener"), P("7_Strategy.py", "Strategy", "candlestick_chart", "Strategy"),
                        P("8_Simulation.py", "Simulation", "play_circle", "Simulation"),
                        P("5_Scorecard.py", "Scorecard", "fact_check", "Scorecard"), P("6_Track_Record.py", "Track Record", "history", "Track_Record")],
})
pg.run()
