# earnings-analyst-agents

# Earnings Analyst Agents

A multi-agent workflow in Python: type a stock ticker, get a fact-checked one-page brief.

## How it works
1. **Analyst agent** pulls market data using a tool (yfinance)
2. **Writer agent** turns the analyst's notes into a short brief
3. **Critic agent** checks every claim against the notes; the Writer revises if needed (max 2 rounds)

## Run it
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"
python run.py AAPL

## Example output
See the `outputs/` folder.

## What I learned
- [the Critic caught an invented figure]

*Not investment advice.*