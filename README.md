# 🐋 Hyperliquid Whale Signal Bot

A lightweight bot that monitors large trades and positions on **Hyperliquid** and sends instant signals to **Telegram**. Perfect for tracking whale activity and catching big moves early!

## ✨ What It Does

- 🔍 **Monitors Hyperliquid** for large trades (customizable threshold)
- 🐋 **Tracks whale wallets** and their positions
- 📱 **Instant Telegram alerts** when whales make moves
- 📊 **Position tracking** for known whales
- 🎯 **Asset filtering** - track specific assets or all of them

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone <your-repo-url>
cd whale_follower

# Install dependencies
pip install -r requirements.txt
```

### 2. Get Telegram Bot Token

You need a Telegram bot to receive whale signals:

1. Open Telegram and message [@BotFather](https://t.me/BotFather)
2. Type `/newbot` and follow instructions
3. Save your bot token (looks like `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)
4. Message [@userinfobot](https://t.me/userinfobot) to get your Chat ID

### 3. Configure

```bash
# Copy example config
cp .env.example .env

# Edit .env file with your settings
nano .env
```

**Minimum required configuration:**

```bash
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

**Optional configuration:**

```bash
# Whale detection thresholds
WHALE_THRESHOLD_USD=50000          # Minimum trade size to track
MIN_POSITION_SIZE_USD=100000       # Minimum position size to track

# Track specific assets only (comma-separated)
TRACKED_ASSETS=BTC,ETH,SOL,ARB    # Or leave empty for all assets

# Track specific wallet addresses (if you know some whales)
WHALE_ADDRESSES=0x123...,0xabc...
```

### 4. Run

```bash
python run.py
```

You'll see:
```
🐋 Hyperliquid Whale Signal Bot Starting...
✅ Bot is running! Whale signals will be sent to Telegram.
```

## 📱 Telegram Signal Format

When a whale trade is detected, you'll receive a message like:

```
🐋 WHALE TRADE DETECTED

🟢 LONG
Asset: BTC
Size: 15.5000
Price: $43,250.00
Value: $670,375
Wallet: 0x1234...5678
Time: 2024-01-15 14:32:15
```

For large positions:

```
🐋 WHALE POSITION

📈 LONG
Asset: ETH
Size: 500.0000
Entry: $2,250.00
Current: $2,310.00
Value: $1,155,000
Leverage: 5.0x
🟢 P&L: $30,000.00
Wallet: 0xabcd...ef01
```

## ⚙️ Configuration Options

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `TELEGRAM_BOT_TOKEN` | Your Telegram bot token | **Required** |
| `TELEGRAM_CHAT_ID` | Your Telegram chat ID | **Required** |
| `WHALE_THRESHOLD_USD` | Minimum trade size to alert | `50000` |
| `MIN_POSITION_SIZE_USD` | Minimum position size to track | `100000` |
| `TRACKED_ASSETS` | Comma-separated list of assets | All assets |
| `WHALE_ADDRESSES` | Comma-separated whale addresses | None |
| `WHALE_DETECTION_INTERVAL` | Scan interval (seconds) | `10` |
| `LOG_LEVEL` | Logging level (INFO/DEBUG) | `INFO` |

### Example Configurations

**Track only BTC and ETH whales:**
```bash
TRACKED_ASSETS=BTC,ETH
WHALE_THRESHOLD_USD=100000
```

**Ultra-sensitive (catch all moves >$10k):**
```bash
WHALE_THRESHOLD_USD=10000
MIN_POSITION_SIZE_USD=50000
WHALE_DETECTION_INTERVAL=5
```

**Track specific known whales:**
```bash
WHALE_ADDRESSES=0x1234567890abcdef,0xfedcba0987654321
```

## 🏗️ Architecture

```
┌─────────────────────────────┐
│   HyperliquidWhaleDetector  │
│  - Scans recent trades      │
│  - Checks whale positions   │
│  - Detects large moves      │
└─────────────┬───────────────┘
              │
              │ EventBus
              │
        ┌─────▼──────┐
        │   Events   │
        └─────┬──────┘
              │
┌─────────────▼───────────────┐
│    TelegramNotifier         │
│  - Formats signals          │
│  - Sends to Telegram        │
└─────────────────────────────┘
```

The bot uses an **event-driven architecture**:
1. Whale detector scans Hyperliquid API
2. When large trade/position found, publishes event
3. Telegram notifier receives event and sends message

## 📊 What Gets Tracked

### Whale Trades
- Large market orders (buy/sell)
- Size and value in USD
- Liquidation events
- Timestamp and wallet

### Whale Positions
- Open positions above threshold
- Entry price and current P&L
- Leverage used
- Position size and value

## 🛠️ Development

### Project Structure

```
whale_follower/
├── src/
│   ├── core/              # Event system & agent framework
│   ├── agents/            # Whale detector & Telegram notifier
│   ├── hyperliquid/       # Hyperliquid API client
│   ├── models/            # Data models
│   ├── config.py          # Configuration management
│   └── main.py            # Entry point
├── .env.example           # Configuration template
├── requirements.txt       # Dependencies
└── README.md             # This file
```

### Adding More Features

Want to extend the bot? Easy additions:

**Add Discord notifications:**
- Create `DiscordNotifier` agent
- Subscribe to whale events
- Send webhooks

**Add more exchanges:**
- Create new detector agent (e.g., `BinanceWhaleDetector`)
- Implement same event pattern
- Use existing Telegram notifier

**Add database storage:**
- Create `DatabaseAgent`
- Store all whale trades
- Query historical patterns

## 🐛 Troubleshooting

**Bot doesn't start:**
- Check you have `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`
- Verify bot token is valid (message @BotFather)

**No signals received:**
- Check whale threshold isn't too high
- Verify assets are correctly specified
- Check logs for errors: `tail -f logs/whale_signals.log`

**Rate limiting errors:**
- Increase `WHALE_DETECTION_INTERVAL`
- Reduce number of tracked assets

## ⚠️ Important Notes

- This bot is **read-only** - it never trades on your behalf
- It only monitors public Hyperliquid data
- Whale addresses are public blockchain data
- No API keys or private data required (except Telegram)

## 📝 License

MIT License - See LICENSE file

## 🤝 Contributing

Contributions welcome! See CONTRIBUTING.md

## 💡 Ideas for Extension

- Add more exchanges (Binance, Bybit, etc.)
- Machine learning to classify whale behavior
- Historical data analysis
- Discord/Slack/Email notifications
- Web dashboard for visualization
- Mobile app

## ⭐ Star This Repo

If you find this bot useful, give it a star! ⭐

---

**Made with ❤️ for crypto traders**

*Disclaimer: This is for educational and informational purposes only. Always do your own research before making trading decisions.*
