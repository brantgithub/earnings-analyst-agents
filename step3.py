import anthropic
import yfinance as yf

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"   # one place to change the model for every agent

# --- THE TOOL (same as step 2) ---
def get_stock_data(ticker):
    info = yf.Ticker(ticker).info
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

# --- THE ORCHESTRATOR (plain Python that connects the agents) ---
ticker = "AAPL"

print("Analyst working...")
notes = run_agent(ANALYST_PROMPT, f"Analyze the stock {ticker}.", tools)
print("\n--- ANALYST NOTES ---\n" + notes)

print("\nWriter working...")
brief = run_agent(WRITER_PROMPT, f"Analyst notes:\n{notes}")  # no tools here
print("\n--- FINAL BRIEF ---\n" + brief)