# Development and releases

Install Node 22.12+ and uv, then activate the pinned Python environment and install client tools:

```bash
. ./activate.sh
npm --prefix frontend ci
pre-commit install
cd frontend
npx playwright install chromium webkit
cd ..
inv --list
```

If migrating from the temporary custom hook, first run `git config --unset core.hooksPath`.
`inv pre` runs the pre-commit framework, including Ruff, Pyrefly, generated-contract drift,
module sizes and client formatting. Run `uv run inv test` for the full
macOS gate. CI also runs the Python tests and the real Coach background-service check on Linux and Windows. Tests use fake speech and silent browser audio.

Browser tests reuse one Python server per worker. Before each test, the harness waits for
in-flight preparation and creates a fresh app with its own data directory, clock and random
generator; browser contexts remain fresh too. The harness wakes Coach on submission instead
of holding its production open claim, while retaining the real HTTP preparation and fake
CLI/TTS boundaries. Offline-Coach tests disable that wake-up. Playwright logs individual test
timings so slow cases remain visible in CI.

Keep business-rule matrices in Python service/API tests and client units. Vue render tests
check presentation branches without browser startup; real browsers verify event handling,
navigation, recovery, layout and native media against the built client and real server. Seed
prerequisite history through the public API before opening the page instead of replaying the
same practice journey in every browser case. Retain representative complete journeys and
both engines' browser-specific coverage; moving assertions to faster layers must preserve the
behavior they protect.

`inv reqs` upgrades the dependency lock and pre-commit hook revisions. Review and commit both
changes. `inv uv` installs or upgrades uv. `inv docs-en` serves a local documentation preview at
<http://127.0.0.1:8001>; `inv build-docs` builds the site in `build/docs/site/`.
Documentation and Allure reports are published to the `gh-pages` branch by their workflows.
Configure GitHub Pages to serve the root of that branch. CI provides coverage comments and
integrations with [Codecov](https://app.codecov.io/gh/andgineer/phrase-gym) and
[Coveralls](https://coveralls.io/github/andgineer/phrase-gym). External coverage
services require their repository setup. The repository scaffold originated with
[cookiecutter-python-package](https://github.com/andgineer/cookiecutter-python-package).

User launch, Coach setup, private access and backups are documented in the
[user guide](../docs/src/en/installation.md).

## Documentation sources

Keep user and external-agent pages in `docs/src/<language>/` and list navigable pages in
`docs/mkdocs.yml`. The build copies each language directory into `build/docs/src/`;
`pymdownx.snippets` resolves shared includes from `docs/includes/` when rendering the pages.
Development and release guidance belongs in `specs/`, outside the user site.

The AI agent instructions have one English source: `docs/includes/agent-add-phrases.md`.
Every language's `agent-add-phrases.md` page must include it with
`--8<-- "agent-add-phrases.md"`. Translate only the page title and learner-facing introduction;
do not copy or translate the shared instructions. Keep the shared file outside `docs/src/`
so the build does not treat it as another language directory. The card content rules inside it
come from `src/phrase_gym/coach/prompts/content-rules.md`, which the Coach prompts also use;
the snippets base path includes that package folder so the installed Coach and the guide read
one file.

## Build a distributable

```bash
uv run inv build
```

This builds the Vue client into `src/phrase_gym/server/static/` before the Python wheel and
source distribution. Do not publish a wheel built from an outdated client.
`src/phrase_gym/__about__.py` is the package-version source;
Hatch reads it for both distributions.

A database schema change adds the next numbered SQL step under the server's schema directory
and a test that upgrades a database from the previous version while keeping its rows. Never edit
a step that has reached `main`; correct it with a new step.

`inv build-frontend` rebuilds only the Vue client. `inv run --build` builds the client and starts
the server; `inv run` starts the server with the existing client build. Pre-commit contains the
Ruff configuration and runs Pyrefly directly. Invoke provides the build, test and server tasks.

## Publish a release

From a clean `main` synchronized with `origin/main`, choose an increment:

```bash
inv version
inv ver-bug --dry-run
inv ver-bug       # patch
inv ver-feature   # minor
inv ver-release   # major
```

The version task asks for confirmation, updates the version and `uv.lock`, and regenerates the
API contract. It stages and commits those files, creates an annotated `vMAJOR.MINOR.PATCH` tag,
and atomically pushes the branch and tag. Git runs the installed hooks during the commit.
The tag workflow verifies tag/version agreement, runs CI for that exact tag, builds the package,
publishes to PyPI using `PYPI_USERNAME` and `PYPI_PASSWORD` repository secrets, and creates a GitHub
release with the same tag. Ordinary branch pushes do not publish a package.

`scripts/verup.sh ss` prints a PEP 440 snapshot identifier without publishing.
`scripts/verup_action.sh` retains the scaffold's shortened-tag helper; major/minor tags are not
package releases. Use the Invoke commands above for PyPI releases. Restoring or testing this
tooling does not itself create a release tag.
