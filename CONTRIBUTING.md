# Contributing

Thanks for your interest in contributing to Cortex Memory.

## Setup

```bash
git clone https://github.com/thebunnyweb/cortext-memory.git
cd cortext-memory
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[local]'
```

## Running the simulation

```bash
cp .env.example .env   # add your ANTHROPIC_API_KEY
python examples/simulate.py
```

All 9 steps must pass before submitting a PR.

## Pull requests

- Keep changes focused — one thing per PR
- Run the simulation and confirm all steps pass
- Update `CHANGELOG.md` under an `[Unreleased]` section

## Reporting bugs

Open an issue at https://github.com/thebunnyweb/cortext-memory/issues with:
- Python version
- Cortex version (`pip show cortex-memory`)
- Minimal reproduction script
- Full error traceback
