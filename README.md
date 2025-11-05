# 🐋 Whale Follower - Advanced Trading Bot

An intelligent whale trading bot with multi-agent swarm architecture that detects large cryptocurrency transactions and executes automated trading strategies.

## 🌟 Features

- **🤖 Multi-Agent Architecture**: Specialized agents working collaboratively
  - Whale Detection Agent: Monitors blockchain for large transactions
  - Strategy Analysis Agent: Evaluates trading opportunities
  - Risk Management Agent: Controls exposure and position sizing
  - Execution Agent: Places and manages trades
  - Alert Agent: Real-time notifications

- **📊 Whale Detection**: Real-time monitoring of large trades across multiple chains
- **🎯 Automated Trading**: Execute trades based on configurable strategies
- **⚠️ Risk Management**: Advanced position sizing and portfolio protection
- **📱 Multi-Channel Alerts**: Telegram, Discord, and more
- **📈 Strategy Framework**: Easily add custom trading strategies
- **🔄 Event-Driven**: Asynchronous, high-performance architecture

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Coordinator Agent                         │
│            (Orchestrates Agent Collaboration)                │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌───────▼────────┐   ┌────────▼────────┐   ┌───────▼────────┐
│ Whale Detection│   │    Strategy     │   │ Risk Management│
│     Agent      │──▶│  Analysis Agent │──▶│     Agent      │
└────────────────┘   └─────────────────┘   └────────────────┘
        │                     │                     │
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              │
                    ┌─────────▼──────────┐
                    │  Execution Agent   │
                    └─────────────────────┘
                              │
                    ┌─────────▼──────────┐
                    │    Alert Agent     │
                    └─────────────────────┘
```

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/whale_follower.git
cd whale_follower

# Install dependencies (using Poetry)
poetry install

# Or using pip
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env
# Edit .env with your API keys and configuration
```

### Configuration

1. Add your blockchain RPC URLs (Alchemy, Infura, etc.)
2. Configure exchange API keys (Binance, Coinbase, etc.)
3. Set up notification services (Telegram, Discord)
4. Adjust whale detection threshold and trading parameters

### Running the Bot

```bash
# Start the bot
poetry run python -m src.main

# Or with Python
python -m src.main
```

## 📋 Configuration

### Whale Detection

```python
WHALE_THRESHOLD_USD = 100000  # Minimum transaction size to track
WHALE_DETECTION_INTERVAL = 10  # Seconds between checks
```

### Trading Parameters

```python
MAX_POSITION_SIZE_USD = 10000  # Maximum size per trade
MAX_PORTFOLIO_RISK_PERCENT = 2.0  # Maximum portfolio risk
ENABLE_LIVE_TRADING = False  # Set to True for live trading
```

### Strategies

Strategies are defined in `src/strategies/`. Each strategy implements:
- Entry conditions
- Exit conditions
- Position sizing
- Risk parameters

## 🎯 Strategy Examples

### Copy Trading Strategy
Follow whale trades with configurable delay and position sizing

### Reversal Strategy
Take opposite positions when whales dump/pump

### Smart Money Flow
Track cumulative whale activity for trend detection

### Adaptive Strategy
Machine learning-based strategy that adapts to market conditions

## 🔐 Security

- Never commit `.env` file with real API keys
- Use environment variables for all sensitive data
- Start with paper trading (`ENABLE_LIVE_TRADING=false`)
- Implement proper risk management before going live

## 🧪 Testing

```bash
# Run tests
poetry run pytest

# With coverage
poetry run pytest --cov=src tests/
```

## 📊 Monitoring

- Real-time logs in `logs/whale_follower.log`
- Dashboard (coming soon)
- Performance metrics and analytics

## 🤝 Contributing

Contributions welcome! Please read our contributing guidelines first.

## ⚠️ Disclaimer

This software is for educational purposes only. Trading cryptocurrencies carries significant financial risk. Always do your own research and never invest more than you can afford to lose.

## 📄 License

MIT License - see LICENSE file for details
