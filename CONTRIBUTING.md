# Contributing to AutoVault

Thank you for contributing to AutoVault. This document describes the local development, verification, and security workflow.

## Development Workflow

### Branch Strategy

- `master` — Baseline stable branch
- `hack2skill-submission` — Audited submission branch with verified ML, security, and frontend fixes
- `feat/*` / `fix/*` / `security/*` — Scoped working branches created off the active baseline

### Making Changes

1. Create a branch off the current target branch:
   ```bash
   git checkout -b fix/my-scoped-change
   ```
2. Keep changes focused and modular, following [Conventional Commits](https://www.conventionalcommits.org/):
   - `feat`: New feature
   - `fix`: Bug fix
   - `security`: Security hardening or validation fix
   - `test`: Test or benchmark coverage
   - `docs`: Documentation and reproducibility updates
3. Run the verification checks locally before pushing:
   ```bash
   python -m pytest --cov=agent --cov=app --cov=ml --cov=eval --cov=scripts --cov-report=term-missing -v
   python -m bandit -r agent/ app/ mcp-server/ ml/ scripts/ run.py -ll
   python -m mypy app ml
   npm run lint
   npm run build
   ```
4. Never commit `.env`, API keys, private keys, or binary model weights (`ml/artifacts/*.joblib`).

## Code Quality & Security Standards

- **Python**: Include type hints on public functions, docstrings on public classes/functions, and `logging` instead of bare `print()` inside runtime modules.
- **Path Safety**: Resolve any user-supplied filesystem paths through `agent/security_utils.py:resolve_safe_path()` bounded to `ALLOWED_BASE_DIR`.
- **Safe Testing**: Test detection logic strictly with harmless simulated activity (`python -m scripts.simulate_activity` or `python -m scripts.run_demo_e2e`). Never introduce real encryption or destructive system commands.

## License

By contributing, you agree that your contributions will be licensed under the repository's MIT License ([`LICENSE`](LICENSE)).
