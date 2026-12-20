# Development and releases

For the installed package, see the [learner guide](../docs/src/en/index.md).
For a checkout, install uv and Node 22.12+ on an LTS release (see [`.nvmrc`](../.nvmrc)).
Use the pinned Python 3.13 environment and install the client tools and hooks.

```bash
uv sync --frozen
npm --prefix frontend ci
uv run pre-commit install
(cd frontend && npx playwright install chromium webkit)
uv run inv --list
```

Run `. ./activate.sh` to use the unprefixed `inv` commands below. If migrating from the
temporary custom hook, first run `git config --unset core.hooksPath` before installing hooks.

## Run from a checkout

`uv run inv run --build` builds the Vue client and starts Phrase Gym at
<http://127.0.0.1:8000>. `uv run inv run` reuses the built client. To start the server
directly, run `npm --prefix frontend run build` followed by `uv run phrase-gym run`.
Use `--data-dir` with the direct command for an isolated library outside the checkout.
Keep real recordings and learner data out of development fixtures.

With Tailscale connected, `uv run inv run --build --tailscale` sets the machine’s default
HTTPS Serve route to `127.0.0.1:8000` and passes the exact origin to the server. Check
`tailscale serve status` first to avoid replacing another app’s route. Subsequent `inv run`
calls reuse a matching route automatically. Without one they stay local. The packaged
command takes an explicit origin as described in [private access](../docs/src/en/private-access.md).

### Running Coach from source

Use `uv run phrase-gym-coach` in a second terminal for local integration.
`uv run phrase-gym-coach install` registers the executable from this checkout and therefore
runs the code checked out here. Restart it after edits. The install report and `--version`
identify the checkout. For installed service behaviour, see the
[service boundary](architecture.md#package-and-commands).

Keep [speech runtimes and models](coach-speech.md) in Coach’s user data folder.
The service writes `logs/coach-service.log` there by default. Preparation attempts use
`attempts/` in the per-user Coach cache. Successful attempt directories are removed.
`PHRASE_GYM_COACH_WORKSPACE` overrides attempt storage and, when set at service
registration, the service log root. Failed attempts can contain prompts, answers and logs.
Keep these private and separate from [developer measurements](coach-measurement.md).

## HTTP API

The running server exposes its [OpenAPI schema](http://127.0.0.1:8000/openapi.json) and
[interactive reference](http://127.0.0.1:8000/docs). Adjust the address for a different
port. An integration should use the contract of the running version. For the external
import workflow, see the [agent handoff](../docs/includes/agent-add-phrases.md#api-handoff).

Python owns the contract. After changing API shapes, regenerate and review both
[OpenAPI](../frontend/openapi.json) and the [TypeScript types](../frontend/src/api.generated.ts).

```bash
uv run python scripts/generate_api.py && npm --prefix frontend run api-types
```

## Verification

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
changes. `inv uv` installs or upgrades uv.
Documentation and Allure reports are published to the `gh-pages` branch by their workflows.
Configure GitHub Pages to serve the root of that branch. CI provides coverage comments and
integrations with [Codecov](https://app.codecov.io/gh/andgineer/phrase-gym) and
[Coveralls](https://coveralls.io/github/andgineer/phrase-gym). External coverage
services require their repository setup. The repository scaffold originated with
[cookiecutter-python-package](https://github.com/andgineer/cookiecutter-python-package).

## Documentation sources

`inv docs-en` and `inv docs-ru` preview one language at <http://127.0.0.1:8001>.
`inv build-docs` builds both languages into `build/docs/site/` with strict checks.
English lives at the site root and Russian under `ru/`. Keep the same page filenames
in each language. The [language menu](../docs/mkdocs.yml) uses the published site paths.

Use the [homepage](../docs/src/en/index.md) to show the app in action with current screenshots,
a few highlights and a prominent install link. Keep the [site navigation](../docs/mkdocs.yml)
for brief help with setup and tasks outside the app. Skip walkthroughs of visible controls.
Keep the shareable agent handoff out of learner navigation and search. Put checkout commands,
API integration, runtime constraints, evidence and release operations in `specs/`.

Keep each screenshot and icon once in `docs/common/images/`. The build merges `docs/common/`
into each language’s staged source under `build/docs/src/`. Reference images as local files,
for example `images/practice-cue.png`. Use Zensical’s built-in grids and buttons for layout.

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

`inv build-frontend` rebuilds only the Vue client.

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
