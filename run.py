import anthropic
import yfinance as yf

import argparse                  # reads what you type after "python run.py"
from datetime import date        # for putting today's date in filenames
from pathlib import Path         # for creating folders and writing files

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"   # one place to change the model for every agent

# --- THE TOOL (same as step 2) ---
def get_stock_data(ticker):
    # try/except: if the internet or Yahoo fails, we catch the error
    # instead of letting the whole program crash.
    try:
        info = yf.Ticker(ticker).info
    except Exception as e:
        return {"error": f"Could not fetch data: {e}"}

    # A fake ticker comes back empty or without a price.
    # We return an "error" key so the rest of our code can detect it.
    if not info or info.get("currentPrice") is None:
        return {"error": f"No data found for ticker '{ticker}'."}

    return {
        "name": info.get("longName"),
        "price": info.get("currentPrice"),
        "market_cap": info.get("marketCap"),
        "pe_ratio": info.get("trailingPE"),
        "revenue": info.get("totalRevenue"),
        "profit_margin": info.get("profitMargins"),
    }

# The menu entry that tells Claude the tool exists (same as step 2).
tools = [{
    "name": "get_stock_data",
    "description": "Get key financial data for a stock ticker like AAPL.",
    "input_schema": {
        "type": "object",
        "properties": {"ticker": {"type": "string"}},
        "required": ["ticker"],
    },
}]

# A lookup table: tool name (text) -> the real Python function.
# This lets us support many tools later without extra if-statements.
TOOL_FUNCTIONS = {"get_stock_data": get_stock_data}

# --- THE REUSABLE AGENT ---
# Every agent is just: a role (system_prompt) + a task (user_message)
# + optional tools. It returns the agent's final text answer.
def run_agent(system_prompt, user_message, tools=None):
    messages = [{"role": "user", "content": user_message}]

    while True:
        # Build the request. Only include "tools" if this agent has any.
        request = {
            "model": MODEL,
            "max_tokens": 1000,
            "system": system_prompt,   # this agent's personality and rules
            "messages": messages,
        }
        if tools:
            request["tools"] = tools

        response = client.messages.create(**request)

        # No tool requested? The agent is done, so leave the loop.
        if response.stop_reason != "tool_use":
            break

        # Save Claude's tool request, then run each requested tool.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [tool] {block.name}({block.input})")
                func = TOOL_FUNCTIONS[block.name]   # find the real function
                data = func(**block.input)          # run it
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(data),
                })
        messages.append({"role": "user", "content": results})

    # Join all text blocks in the final response into one string.
    return "".join(b.text for b in response.content if b.type == "text")


# --- AGENT ROLES (just system prompts) ---
ANALYST_PROMPT = (
    "You are a financial data analyst. Use the tool to get data. "
    "Write 4-6 bullet points of key findings. Only state facts from "
    "the tool results, and say clearly what data is missing."
)
WRITER_PROMPT = (
    "You are a financial writer. Turn the analyst's notes into a short, "
    "clear one-paragraph brief for a non-expert. Do not add any numbers "
    "that are not in the notes. End with: 'Not investment advice.'"
)

# --- NEW AGENT ROLE: THE CRITIC ---
# Its only job is to compare the draft against the notes.
# We force a simple reply format so our code can read it:
# either exactly "APPROVED" or "REVISE: ..." with a list of problems.
CRITIC_PROMPT = (
    "You are a strict fact-checker. You receive ANALYST NOTES and a "
    "DRAFT BRIEF. Check that every number and claim in the draft is "
    "supported by the notes. If everything is supported, reply with "
    "exactly: APPROVED. Otherwise reply with 'REVISE:' followed by a "
    "short list of the problems."
)

# Safety limit so the loop can never run forever (and cost you money).
MAX_REVISIONS = 2

# --- THE WORKFLOW, WRAPPED IN A FUNCTION ---
# Putting it in a function lets us call it with any ticker.
# It returns both the analyst notes and the final brief.
# "log" is a function that receives progress messages.
# By default it's print (so the command line works exactly as before).
# The web app will pass in its own function to show messages on screen.
def analyze(ticker, log=print):
    # Check the ticker BEFORE spending any API credits.
    check = get_stock_data(ticker)
    if "error" in check:
        raise ValueError(check["error"])

    log(f"🔎 Analyst: gathering data for {ticker}...")
    notes = run_agent(ANALYST_PROMPT, f"Analyze the stock {ticker}.", tools)
    log("✅ Analyst: notes ready")

    log("✍️ Writer: drafting the brief...")
    brief = run_agent(WRITER_PROMPT, f"Analyst notes:\n{notes}")

    for attempt in range(1, MAX_REVISIONS + 1):
        log(f"🧐 Critic: reviewing (round {attempt})...")
        review = run_agent(
            CRITIC_PROMPT,
            f"ANALYST NOTES:\n{notes}\n\nDRAFT BRIEF:\n{brief}",
        )

        if review.strip().startswith("APPROVED"):
            log("✅ Critic: approved")
            break

        # Show the Critic's complaint so viewers can see the loop working.
        log(f"⚠️ Critic found problems: {review[:200]}")
        log("✍️ Writer: revising...")
        brief = run_agent(
            WRITER_PROMPT,
            f"Analyst notes:\n{notes}\n\n"
            f"Your previous draft:\n{brief}\n\n"
            f"Fix these problems:\n{review}",
        )

    return notes, brief

# --- THE COMMAND-LINE PART ---
def main():
    # argparse reads the words you type after "python run.py".
    parser = argparse.ArgumentParser(description="Earnings analyst agent team")
    parser.add_argument("ticker", help="Stock ticker, e.g. AAPL")
    args = parser.parse_args()
    ticker = args.ticker.upper()   # "aapl" becomes "AAPL"

    try:
        notes, brief = analyze(ticker)
    except ValueError as e:
        # Print a friendly message instead of a scary traceback.
        print(f"Error: {e}")
        raise SystemExit(1)   # exit the program with an error code

    # Save the result to outputs/AAPL_2026-11-26.md
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)   # create the folder if it's missing
    out_file = out_dir / f"{ticker}_{date.today()}.md"
    out_file.write_text(
        f"# {ticker} brief\n\n{brief}\n\n## Analyst notes\n\n{notes}\n"
    )

    print("\n--- FINAL BRIEF ---\n" + brief)
    print(f"\nSaved to {out_file}")

# This line means: only run main() when you run this file directly
# (not when another file imports it).
if __name__ == "__main__":
    main()

