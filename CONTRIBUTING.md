# Contributing

Thank you for your interest in the Enterprise AI Compliance Harness. Contributions that improve correctness, security, interoperability, documentation and test coverage are welcome.

## Development setup

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/) (or pip).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[all,dev,postgres]"
.venv/bin/ai-harness --config config.yaml check-config
```

## Quality gates

Every change must pass the same checks as CI:

```bash
.venv/bin/ruff check .
.venv/bin/mypy src
.venv/bin/pytest -q
```

If you touch the Helm chart or workflows:

```bash
helm lint charts/enterprise-ai-compliance-harness
helm template compliance charts/enterprise-ai-compliance-harness > /dev/null
.venv/bin/python -c "import yaml, pathlib; [yaml.safe_load(pathlib.Path(f).read_text()) for f in ['config.yaml', 'docker-compose.yml', '.github/workflows/ci.yml', '.github/workflows/release.yml']]"
```

If you change the Web Console, keep the `de`/`en`/`fr` translation keys identical (covered by `tests/test_console.py`) and do not introduce external URLs or build steps.

## Guidelines

- **Backward compatibility:** preserve existing public API endpoints, CLI commands, SDK exports and `DE`/`EN`/`FR` behavior; extend them compatibly.
- **No stubs:** every endpoint, CLI command, UI control and metric must be wired to real code and covered by tests.
- **Honest tests:** test behavior, not mocks of your own code; do not weaken assertions to pass.
- **Security:** never commit secrets, tokens or personal data. Use environment variables and `.env.example` placeholders.
- **Policy changes:** update `config.yaml` and the relevant tests when you change rules, and run `ai-harness policy validate config.yaml`.
- **Docs:** update README and `docs/` when behavior or operations change.
- **Disclaimers:** keep legal disclaimers intact. The project is technical enforcement software, not legal advice or certification.

## Pull request process

1. Fork the repository and create a topic branch.
2. Keep commits focused; write clear commit messages describing why the change is needed.
3. Add or update tests for your change.
4. State which checks you ran and their results, and anything you could not run locally.
5. Sign off your commits (`git commit -s`) to certify the Developer Certificate of Origin.

## Reporting issues

Use GitHub issues for bugs and feature proposals. For security vulnerabilities follow `SECURITY.md` and report privately instead of opening a public issue.

## Code of conduct

Participation is covered by `CODE_OF_CONDUCT.md`.
