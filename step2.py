# --- IMPORTS: bring in the libraries we need ---
import anthropic          # talks to Claude
import yfinance as yf     # fetches stock data from Yahoo Finance

# --- CREATE THE CLIENT ---
# Automatically reads your ANTHROPIC_API_KEY from the environment.
client = anthropic.Anthropic()

# --- THE TOOL: a normal Python function ---
# Claude can't browse Yahoo Finance itself. We write the function,
# and Claude asks us to run it when it needs data.
def get_stock_data(ticker):
    info = yf.Ticker(ticker).info   # download data for this ticker
    # Return only the fields we care about, as a dictionary.
    # .get() returns None instead of crashing if a field is missing.
    return {
        "name": info.get("longName"),
        "price": info.get("currentPrice"),
        "market_cap": info.get("marketCap"),
        "pe_ratio": info.get("trailingPE"),
        "revenue": info.get("totalRevenue"),
        "profit_margin": info.get("profitMargins"),
    }

# --- THE TOOL MENU: tells Claude the tool exists ---
# Claude reads the "description" to decide WHEN to use the tool,
# and "input_schema" to know WHAT to send it.
tools = [{
    "name": "get_stock_data",
    "description": "Get key financial data for a stock ticker like AAPL.",
    "input_schema": {
        "type": "object",
        "properties": {"ticker": {"type": "string"}},  # one input: a text ticker
        "required": ["ticker"],
    },
}]

# --- THE CONVERSATION SO FAR ---
# A list of messages. We keep adding to it as the agent works.
messages = [{"role": "user", "content": "How is Apple doing financially?"}]

# --- THE AGENT LOOP ---
# Keep asking Claude until it stops asking for tools.
while True:
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=1000,
        tools=tools,          # hand Claude the tool menu
        messages=messages,    # send the whole conversation so far
    )

    # stop_reason tells us why Claude stopped.
    # If it's NOT "tool_use", Claude has a final answer, so exit the loop.
    if response.stop_reason != "tool_use":
        break

    # Save Claude's request (including its tool call) in the conversation.
    messages.append({"role": "assistant", "content": response.content})

    # Run every tool Claude asked for and collect the results.
    results = []
    for block in response.content:
        if block.type == "tool_use":                  # this block is a tool request
            print("Running tool for:", block.input)   # so you can watch it work
            data = get_stock_data(**block.input)      # RUN our function
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,   # links the result to Claude's request
                "content": str(data),      # the data, as text
            })

    # Send the results back to Claude, then the loop repeats.
    messages.append({"role": "user", "content": results})

# --- PRINT THE FINAL ANSWER ---
# The response can hold several blocks; we print only the text ones.
for block in response.content:
    if block.type == "text":
        print(block.text)