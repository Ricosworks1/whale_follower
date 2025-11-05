# Contributing to Whale Follower

Thank you for your interest in contributing to Whale Follower! This document provides guidelines for contributions.

## Development Setup

1. Clone the repository
2. Install dependencies: `poetry install` or `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and configure
4. Run tests: `pytest`

## Code Style

- Use Black for code formatting: `black .`
- Use Ruff for linting: `ruff check .`
- Use MyPy for type checking: `mypy src/`
- Follow PEP 8 guidelines

## Adding New Strategies

To add a new trading strategy:

1. Create a new file in `src/strategies/`
2. Inherit from `BaseStrategy`
3. Implement `analyze()` and `calculate_position_size()` methods
4. Add tests in `tests/test_strategies.py`
5. Register in `StrategyAnalyzerAgent`

Example:

```python
from src.strategies.base import BaseStrategy, StrategyConfig
from src.models.whale import WhaleTransaction
from src.models.trading import TradingSignal

class MyStrategy(BaseStrategy):
    async def analyze(self, whale_tx: WhaleTransaction) -> Optional[TradingSignal]:
        # Your strategy logic here
        pass

    def calculate_position_size(self, whale_tx: WhaleTransaction, confidence: float) -> float:
        # Your position sizing logic
        pass
```

## Adding New Agents

To add a new agent:

1. Create a new file in `src/agents/`
2. Inherit from `Agent`
3. Implement required methods: `initialize()`, `update()`, `process_event()`
4. Subscribe to relevant events in `_subscribe_events()`
5. Register in `main.py`

## Testing

- Write tests for all new features
- Maintain test coverage above 80%
- Run tests before submitting PR: `pytest --cov=src tests/`

## Pull Request Process

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes
4. Run tests and linting
5. Commit with clear messages
6. Push to your fork
7. Create a Pull Request

## Code Review

- All PRs require review before merging
- Address review comments promptly
- Keep PRs focused and reasonably sized

## Reporting Issues

- Use GitHub Issues
- Provide clear description and steps to reproduce
- Include logs and error messages
- Tag appropriately (bug, enhancement, etc.)

## Security

- Never commit API keys or secrets
- Use environment variables for sensitive data
- Report security issues privately

## Questions?

Open an issue or discussion on GitHub.
