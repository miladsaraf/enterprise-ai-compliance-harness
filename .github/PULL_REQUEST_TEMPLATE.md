## Summary

Describe what this pull request changes and why.

## Related issues

Closes #

## Type of change

- [ ] Bug fix
- [ ] Security hardening
- [ ] New feature (backwards compatible)
- [ ] Documentation
- [ ] Refactoring or maintenance

## Checks run

Paste the commands you ran and their results.

- [ ] `ruff check .`
- [ ] `mypy src`
- [ ] `pytest -q` (zero warnings)
- [ ] `helm lint charts/enterprise-ai-compliance-harness`
- [ ] `helm template compliance charts/enterprise-ai-compliance-harness > /dev/null`
- [ ] `mkdocs build --strict` (documentation changes)
- [ ] Relative link check across `README*.md` and `docs/*.md`

## Compatibility and security

- [ ] Existing API endpoints, CLI commands and SDK exports stay backwards compatible (or the breaking change is documented in `CHANGELOG.md`).
- [ ] New or changed behaviour has regression tests.
- [ ] No secrets, raw prompts, personal data or real customer data are included in code, tests, logs or screenshots.
- [ ] Documentation and the English/German/French/Italian/Spanish READMEs are updated where behaviour changed.
- [ ] Commits include a `Signed-off-by` trailer.

## Notes for reviewers

Anything specific to review, open questions, or steps that could not be run locally (for example Docker or a hosted environment).
