import streamlit as st
from run import analyze   # reuse the workflow we already built

# Streamlit treats "$" as math formatting, which garbles dollar amounts.
# This helper escapes it so "$480 billion" displays normally.
def safe(text):
    return text.replace("$", "\\$")

# --- PAGE SETUP ---
# --- PAGE SETUP ---
st.set_page_config(page_title="Multi-agent Earnings Analyst", page_icon="📈")
st.title("📈 Multi-agent Earnings Analyst")

# Description: markdown lets us use bold and line breaks.
st.markdown(
    "Three AI **agents** work as a team on any stock ticker. "
    "An **Analyst** pulls live data using a tool, a **Writer** drafts a brief, "
    "and a **Critic** fact-checks it. If the Critic finds an unsupported claim, "
    "the Writer revises in a **review loop** until the brief is approved."
)
st.caption("Not investment advice.")

# --- USAGE LIMIT ---
MAX_QUERIES = 3

# st.session_state remembers values for ONE visitor's browser session.
# We create the counter the first time they arrive.
if "queries_used" not in st.session_state:
    st.session_state.queries_used = 0

# st.empty() reserves a spot on the page that we can update later,
# so the "remaining" number refreshes right after a run finishes.
counter_box = st.empty()

def show_counter():
    remaining = MAX_QUERIES - st.session_state.queries_used
    counter_box.info(
        f"To keep API costs down, each visitor gets **{MAX_QUERIES} analyses** "
        f"per session. Remaining: **{remaining}**."
    )

show_counter()

# --- SIDEBAR: WORKFLOW DIAGRAM ---
# The diagram is written in DOT, a simple text format for graphs.
# Each line like "A -> B" draws an arrow from A to B.
WORKFLOW_DIAGRAM = """
digraph {
    rankdir=TB;
    bgcolor="transparent";
    node [shape=box, style="rounded,filled", fontname="Helvetica",
          fontcolor="#26215C", fillcolor="#EEEDFE", color="#534AB7"];
    edge [color="#888780", fontcolor="#888780", fontname="Helvetica", fontsize=10];

    Ticker [label="Ticker input", shape=ellipse, fillcolor="#F1EFE8", color="#5F5E5A", fontcolor="#2C2C2A"];
    Tool [label="get_stock_data\\n(yfinance tool)", fillcolor="#E1F5EE", color="#0F6E56", fontcolor="#04342C"];
    Final [label="Final brief", shape=ellipse, fillcolor="#F1EFE8", color="#5F5E5A", fontcolor="#2C2C2A"];

    Ticker -> Analyst;
    Analyst -> Tool [dir=both, label=" fetches data"];
    Analyst -> Writer [label=" notes"];
    Writer -> Critic [label=" draft"];
    Critic -> Writer [label=" revise (max 2)", style=dashed];
    Critic -> Final [label=" approved"];
}
"""

# st.sidebar puts content in the left panel instead of the main page.
st.sidebar.header("How it works")
st.sidebar.graphviz_chart(WORKFLOW_DIAGRAM)
st.sidebar.markdown(
    "- **Purple**: agents (LLM calls)\n"
    "- **Green**: a tool (plain Python)\n"
    "- **Dashed arrow**: the review loop"
)

# --- INPUT ---
ticker = st.text_input("Stock ticker", value="AAPL").strip().upper()

remaining = MAX_QUERIES - st.session_state.queries_used

# disabled=True greys the button out once the visitor has no runs left.
if st.button("Run analysis", type="primary", disabled=remaining <= 0):
    # Safety check: the button may still look active right after the last run.
    if st.session_state.queries_used >= MAX_QUERIES:
        st.error("You've used all your analyses for this session.")
        st.stop()

    if not ticker:
        st.warning("Please enter a ticker.")
        st.stop()

    with st.status("Agents working...", expanded=True) as status:
        def log(message):
            st.write(safe(message))

        try:
            notes, brief = analyze(ticker, log=log)
            status.update(label="Done", state="complete", expanded=False)
        except ValueError as e:
            # Bad ticker: no API credits were spent, so it doesn't count.
            status.update(label="Invalid Sticker", state="error")
            st.error(str(e))
            st.stop()

    # Count the run only after it succeeded, then refresh the counter.
    st.session_state.queries_used += 1
    show_counter()

    # --- OUTPUT ---
    st.subheader("Brief")
    st.markdown(safe(brief))
    with st.expander("Analyst notes"):
        st.markdown(safe(notes))