# Plan: Optional Decision Extra

Move the decision feature and `typesafe-sdk` out of core installation into the `decision` extra, while keeping the base package importable without that SDK. A direct import of the decision module without the extra will fail with a clear install instruction. Decision tests will be skipped at collection time when the SDK is absent, and CI will cover both dependency states.

**Steps**

1. **Packaging and import boundary**
   - In `pyproject.toml`, remove `typesafe-sdk>=0.7.5` from core dependencies and define `decision = ["typesafe-sdk>=0.7.5"]` under optional dependencies.
   - Regenerate `uv.lock` and check that TypeSafe is associated with the `decision` extra rather than core requirements.
   - In `src/dhti_elixir_base/decision.py`, make the missing-SDK import error actionable and direct users to install `dhti-elixir-base[decision]`. Catch the missing top-level SDK specifically so unrelated SDK import failures are not mislabeled.
   - Preserve the existing direct-module API; do not add `BaseDecision` to package-root exports as part of this dependency change. Verify importing the core package does not transitively load TypeSafe.
2. **Tests and CI**
   - In `tests/test_decision.py`, call `pytest.importorskip("typesafe_sdk")` before importing `BaseDecision`, so collection skips the whole module when the optional dependency is absent and runs its tests when present.
   - Retain `tests/bootstrap.py`'s conditional TypeSafe setup; confirm bootstrap and other test collection remain successful without the SDK.
   - Extend `.github/actions/setup-python-env/action.yml` with an option to sync dev dependencies without extras, retaining its current all-extras default for existing workflows.
   - Add a base-only pytest CI variant in `.github/workflows/pr.yml` and `.github/workflows/pytest.yml`, alongside the existing all-extras variant. Keep the existing TypeSafe-enabled path to execute decision coverage.
3. **Documentation**
   - Add the installation command `pip install "dhti-elixir-base[decision]"` to the decision section of `README.md` and the feature/install guidance in `docs/decision.md`.
   - Update `notes/decision-module.md` and the usage text in `decision.py`'s module docstring where they describe installing or importing the decision feature.
   - Correct decision-guide examples to use the installed package path (`dhti_elixir_base.decision`) rather than the repository-only `src.dhti_elixir_base` path. Keep `docs/modules.md`'s existing link to the guide.
4. **Verification**
   - In a clean base-only environment, sync the dev group without extras, assert `typesafe_sdk` is unavailable, import `dhti_elixir_base`, then run `pytest tests`; the decision test module should skip cleanly and the rest of the suite should collect/run.
   - In a clean environment with `--group dev --extra decision`, confirm the SDK is installed and run `pytest tests`; decision tests should execute.
   - Run the lock consistency check (`uv lock --locked`), documentation build (`mkdocs build`), and relevant lint/type checks for touched Python files.

**Relevant files**

- `pyproject.toml` — core versus optional dependencies.
- `uv.lock` — lockfile metadata and SDK dependency resolution.
- `src/dhti_elixir_base/decision.py` — optional import behavior and usage docstring.
- `tests/test_decision.py` and `tests/bootstrap.py` — SDK-gated tests and existing conditional bootstrap.
- `.github/actions/setup-python-env/action.yml`, `.github/workflows/pr.yml`, and `.github/workflows/pytest.yml` — both dependency states in CI.
- `README.md`, `docs/decision.md`, `docs/modules.md`, and `notes/decision-module.md` — install guidance and valid package imports.

**Decisions**

- Missing SDK on direct decision-module import produces an actionable error instructing installation of `[decision]`; no placeholder or package-root export is introduced.
- CI will test both base-only and all-extras dependency states.
- Scope excludes unrelated extras and API redesign. Existing `BaseDecision` remains imported from `dhti_elixir_base.decision`.
