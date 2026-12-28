# AGENTS.md

SuperMealPlanner Kitchen is a Home Assistant custom integration: a conversation agent and a full-screen panel for a hands-free kitchen screen. Python 3.14, one plain JavaScript module, no build step. It talks to a [SuperMealPlanner](https://github.com/GeiserX/SuperMealPlanner) server.

## Commands

- Tests: `python tests/run.py -q` (setup in `.github/workflows/ci.yml`) and `node --test "tests/frontend/*.test.js"`
- Lint and format: `uvx ruff check . && uvx ruff format --check .`
- See every view without Home Assistant: open `dev/index.html`

## Rules

- Read `docs/how-it-works.md` first. It is the contract between the Python side and the panel. Change both sides and the page together.
- The SuperMealPlanner token stays in the config entry. It never reaches the browser, a log line or an entity.
- The panel inserts text as text, never as HTML.
- Every spoken or shown string exists in English and Spanish.
- A sentence is a command only when the whole sentence is one. Everything else goes to the chef.
- Every example is fictional: Alex and Sam, and invented dishes.
- A new rule needs a test that fails without it.
- Conventional commits. PR titles say why, not what.
