# Supervaize Hello World

A minimal example demonstrating how to build and deploy agents with **Supervaize** using the **Supervaizer Controller** (**≥ 2.0.0**).

Requires Studio **1.23.0+** for the 2.0 wire (`registration`, flat agent-card `supervaizer`, `supervaizer.job.*` events). You do not deploy Studio.

## What This Example Demonstrates

This project showcases all core Supervaizer concepts:

- **Registration** — What Studio can show (surfaces) and call (actions); jobs start over `POST /a2a`
- **Jobs, cases and steps** — A start form, completed cases, step costs and a deliverable
- **Presentation** — Custom Studio labels (`helloworld_job` / `helloworld_case`) and vertical default layouts
- **Agent parameters** — Environment variables and secrets set in Studio
- **Human in the loop** — A step that waits for an approval
- **Shared resources** — A contact list that Studio can list, edit and import
- **Rule checkpoints** — Mission rules that allow, pause or stop a step
- **Configure screen and analytics** — Agent-defined A2UI surfaces on the job page
- **Guided setup** — A setup plan with validation, a help action, a cost range and a test run
- **Agent profile** — A roster introduction and a full description for the agent page
- **Billable consumption** — One SKU, reported to Studio per greeting
- **Scheduled starts** and **Cloud deployment** (Vercel, or always-on on Railway / Render)

Each topic has a guide at [docs.runwaize.com](https://docs.runwaize.com/docs/supervaizer-controller/core-concepts).

The controller registers two agents: **Hello World AI Agent**, which shows every topic, and **Human-in-the-Loop Agent**, a smaller agent whose cases all wait for an approval.

## Project Structure

```
supervaize_hello_world/
├── supervaizer_control.py   # Agents, parameters, server, handler registration
├── agent_contract.py        # Registration, surface handlers, action dispatcher, job state
├── agent_configurator.py    # Configure screen (job.configurator surface)
├── agent_dashboard.py       # Job and mission analytics dashboards
├── agent_data_resource.py   # Shared contacts resource
├── agent_deliverable.py     # Greeting card artifact
├── agent_rules.py           # Rule checkpoints
├── agent_setup.py           # Guided setup plan, help action, test run
├── agent_profile.py         # Introduction and full description
├── agent_billing.py         # Billing catalog and consumption reports
├── tests/                   # Tests that play Studio against the controller
├── pyproject.toml           # Project dependencies
├── .envrc_template          # Environment variables template
└── README.md
```

## Prerequisites

- Python 3.12 or higher
- [uv](https://docs.astral.sh/uv/) package manager (recommended) or pip
- **Supervaizer ≥ 2.0.0** (declared in `pyproject.toml`; `uv sync` installs it)
- An account at [Supervaize](https://app.supervaize.com) (Studio **1.23.0+** if you register this controller)

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/supervaize/supervaize_hello_world.git
cd supervaize_hello_world
```

### 2. Set up the environment

```bash
uv sync --dev
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

Or with pip (runtime only; use `uv sync --dev` for pytest):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Against a local Supervaizer checkout (editable; `just test` / `just start-studio` use `uv-run` so a bare sync does not wipe it):

```bash
just install-dev-local
```

### 3. Start the server

```bash
supervaizer start
```

Your agent will be available at `http://localhost:8000`.

`supervaizer start --local` (what `just start` runs) never registers with Studio. To register the agent with a Studio, load the Studio env (`SUPERVAIZE_API_URL`, `SUPERVAIZE_API_KEY`, `SUPERVAIZE_WORKSPACE_ID`) and run:

```bash
just start-studio
```

It listens on port 8001 and registers `http://host.docker.internal:8001`, which a Studio running in Docker on this machine can call back. Set `SUPERVAIZER_SERVER_ID` to the server id Studio already knows for this agent; otherwise each run registers a new server and a new agent.
Workspace authorization is required for a Studio-registered controller. With **supervaizer 2.0.1+** and production Studio (`SUPERVAIZE_API_URL=https://app.supervaize.com`), the SDK enables it automatically (issuer `https://studio.supervaize.com`, JWKS under `/w/{workspace_id}/api/v1/workspace-agent-grants/jwks/`). That auto-setup is all-or-nothing: if you set any of `SUPERVAIZER_WORKSPACE_AUTH_ISSUER`, `SUPERVAIZER_WORKSPACE_AUTH_JWKS_URL`, or `SUPERVAIZER_WORKSPACE_AUTH_PUBLIC_KEY`, the SDK derives none of them—set all required pieces yourself (issuer plus JWKS URL or public key). Set `SUPERVAIZER_WORKSPACE_AUTH_*` explicitly only for **2.0.0** or another Studio deployment. A wrong issuer makes job start fail with "Workspace authorization token issuer does not match this server configuration".

## Available Endpoints

Once running, you can access:

| Endpoint                                                                   | Description                                                                   |
| -------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `http://localhost:8000/docs`                                               | API Documentation (Swagger)                                                   |
| `http://localhost:8000/redoc`                                              | API Documentation (ReDoc)                                                     |
| `http://localhost:8000/manage`                                             | Local workbench (inspect jobs; start via `POST /a2a`, not Start/Stop buttons) |
| `http://localhost:8000/.well-known/agents.json`                            | A2A Agent Discovery                                                           |
| `http://localhost:8000/.well-known/agents/hello-world-ai-agent_agent.json` | Agent card (unversioned; flat `supervaizer` registration)                     |
| `http://localhost:8000/.well-known/health`                                 | Health Check                                                                  |

## Data Resources

The `simple_agent` now exposes a **Contacts** data resource via the Supervaizer SDK. Studio renders it as a generic CRUD table — no per-agent UI code required.

The in-memory contacts store (`agent_data_resource.py`) demonstrates the full DataResource pattern:

- `on_list` / `on_get` — read operations
- `on_create` / `on_update` / `on_delete` — write operations
- `on_import` — bulk CSV import (enabled via `importable=True`)

Run E2E tests with:

```bash
just test
```

## Shared Dashboard and Metrics

The simple agent declares the `mission.analytics` surface and a workspace-scoped dataset `hello_cases` (`agent_dashboard.py`). Studio shows an **Analytics** link on the mission page, loads the `Dashboard` document (one dataset with three KPI metrics: cases, distinct cities and completed ratio; a status filter; a Vega-Lite bar chart of cases by city; a table), then queries `dataset.hello_cases.query` and renders the rows.

The same builder answers the `job.analytics` surface: Studio shows it as a **Job Analytics** section on each job page (KPI cards and the chart, no table), and the agent scopes the rows to the job with a `job_ref` in the dataset input. The dataset itself is workspace-scoped: Studio runs a dataset query from a job page only for such a dataset. See the [analytics guide](https://docs.runwaize.com/docs/supervaizer-controller/job-analytics).

The rows come from the jobs this controller started, so on a serverless host they only cover the warm instance.

## Configure Form

The Job Configurator (`job.configurator` surface, `agent_configurator.py`) is the Configure screen of a job. See [Job Configurator](#job-configurator) below.

## Human in the Loop

The simple agent's start form has an **Add human in the loop** checkbox. Each start creates `count` completed cases with random content (a name, a city and a greeting message in the case metadata; the greeting comes from the Job Configurator). With the box checked, one more case waits on a human approval step: Studio renders the `case.step.awaiting` surface and the agent completes the case on `step.awaiting.submit`. See `tests/test_hitl.py`.

## Presentation

`agent_contract.py` sets `registration.presentation` so Studio nav/list copy and layouts are agent-specific:

- **Labels** — `helloworld_job` / `helloworld_jobs`, `helloworld_case` / `helloworld_cases` (omit a key to keep Studio's default "Jobs" / "Cases")
- **Layouts** — job case collection and case step list advertise `vertical` and `horizontal`, default **vertical**

## Steps, deliverables and costs

Every case has a **Start** step and a second step. In a hello case the second step, **Deliver greeting card**, outputs a fake `greeting_card` deliverable (`agent_deliverable.py`). Studio opens it with the read-only `artifact.get` action, which returns the card as Markdown. The card text travels in the artifact title, so it still opens after a restart. In a review case the second step is the human approval.

Each step costs $0.10. Studio adds the step costs up into the case cost, but it reads the job cost from the job snapshot (`information.cost.total_cost`), so the agent reports that total. Studio stops a job through the agent's `job.stop` action (over A2A, not a legacy REST job route).

A new non-job action such as `artifact.get` changes the agent's grant scopes: the workspace must accept the agent grant again on the agent page before Studio can call it.

## Rule checkpoints

The simple agent declares `capabilities.rule_checkpoints` (version 1, phases `before` and `after`) in `agent_contract.py`. The SDK then also declares the `rule.checkpoint.resume` action (job scope). Studio requires both before it starts a job in a mission with rules (`studio/apps/guardrails/services/admission.py`).

`agent_rules.py` runs the flow with the SDK's `RuleCheckpointGate`:

1. `job.start` arrives with an opaque `rule_snapshot` in its input. The agent keeps the gate in memory and returns the steps as `pending`, without the greeting card. The job is `in_progress`: the status contract uses `in_progress` for a running job, case or step, not `active`. Studio knows a case only once a job state has projected it, so no checkpoint is posted yet.
2. Studio never polls a job, so 2 seconds later the agent calls `Account.request_job_refresh` from a background task. It sends `supervaizer.job.refresh_requested`. Studio handles it inline and calls `job.sync` on the agent; the SDK posts with an async client, so the agent's event loop does not freeze. If Studio is slower than 2 seconds, the job waits for a manual **Update**.
3. `job.sync` posts a `before` and an `after` checkpoint per "Deliver greeting card" step to `{api_url}/api/v1/rule-checkpoints/`, with the greeting as business context. An `allow` on `before` completes **Start** and adds the card; an `allow` on `after` completes the step. A `stop` fails the step and the job, and the case delivers no card. If a checkpoint call fails, `job.sync` answers `job.sync.failed` with Studio's answer, and the next `job.sync` asks about the same step again.
4. A `pause` parks the step as `awaiting` with reason `rule_checkpoint` and action `rule.checkpoint.resume`. The decision is taken in the **Rule activity** panel of the job page in Studio, not through the step surface.
5. Studio pushes the decision with `rule.checkpoint.resume`. The SDK's `resume_rule_checkpoint` matches it to the live gate, then the agent finishes the step and runs the remaining checkpoints. Studio reads no job state from the answer to a decision, so the agent calls `Account.push_job_update`. It sends `supervaizer.job.updated` with the job status and every case, and Studio updates the open job page.

Jobs started without rules behave as before. The gate lives in process memory: after a restart (a Vercel cold start) the agent answers a decision with `rule.checkpoint.rejected`. A real agent persists the snapshot with its job. See `tests/test_rule_checkpoints.py`.

## Scheduled Starts

The `simple_agent` advertises `capabilities.scheduled_start: true` in its registration (`agent_contract.py`). With that flag a Studio mission manager can start the agent on a cron schedule (Studio job scheduling, PR #917).

The agent does not run a clock or parse cron. Studio owns the schedule and calls the normal `job.start` action when a firing is due, with:

- a stable `idempotency_key` per occurrence. The agent returns the original job on a retry instead of starting a second one (`_started_jobs` in `agent_contract.py`).
- a top-level `schedule` object (`schedule_id`, `schedule_name`, `run_id`, `run_number`, `occurrence_at`, `trigger`, `cron_expression`, `timezone`, `error_policy`). The agent only names it in its result message.

See `tests/test_scheduling.py` and the SDK contract in `supervaizer/docs/2026_10_SCHEDULED_START.md`.

## Guided Setup, Profile and Billing

All of these are optional for an agent.

- **Setup plan** (`agent_setup.py`). `job_policy.setup.plan` declares the `count` field (1 to 100) and the human-review flag. `job.start.preview` answers with a cost range for the chosen count.
- **Help action.** `count.suggest` (`kind="help"`) proposes one hello per contact. Studio shows the value as an editable draft.
- **Test run.** `job.test` (`dry_run=True`) previews a greeting. It creates no case and costs nothing.
- **Profile** (`agent_profile.py`). Studio shows `introduction` in the roster and the chat opening, and `full_description` on the agent page.
- **Billing** (`agent_billing.py`). The catalog has one SKU, `hello_message`. After an ungoverned `job.start`, the agent reports one record per job in the background, with the key `<job_id>:hello_message`. The owner workspace sets the price in Studio. While the SKU has no price, Studio rejects the record with `no_price`, and the agent logs it.

A new action changes the scopes of the workspace grant, so the owner workspace accepts the grant again on the agent page. See `tests/test_sdk_1_11_features.py`.

## Job Configurator

The `simple_agent` declares the `job.configurator` surface (`agent_configurator.py`). The job page then has a **Configure** tab next to **Operations**. Studio opens a job on Configure while it has no case, and on Operations after that. Studio draws the agent's A2UI `Configurator` document, one tab per section:

| Section         | Component | What it shows                                                                                                        |
| --------------- | --------- | -------------------------------------------------------------------------------------------------------------------- |
| Parameters      | `Form`    | Greeting, signature and shout. **Save parameters** invokes `job.configure` with `{"revision": ..., "value": {...}}`. |
| Review & send   | `Review`  | The readiness checklist (a signature is required) and the primary action **Send greetings**.                         |
| Links & exports | `Table`   | A link and a sample greeting card opened through `artifact.get`. Schema 2 only.                                      |

- **Revision.** Every action quotes the revision it was made from. A stale one gets `configurator.conflict` back and Studio reloads the document.
- **Readiness and primary action.** While an item is `blocked`, Studio disables **Send greetings**. The agent checks again in `job.greet`, which replaces the job's hello cases with new ones built from the saved configuration.
- **Schema negotiation.** Studio sends `supported_schema_versions`; the agent answers at the highest shared version and only emits the `Table` at schema 2.
- **Display labels.** `job_state.job.display` gives Studio the `Hello job` badge and the `Draft — setup incomplete` status until the checklist is done.

Both actions are job-scoped and declared in the registration: Studio refuses a binding to an undeclared action. A new action changes the grant scopes, so the workspace must accept the agent grant again. See `tests/test_configurator.py` and the [Job Configurator guide](https://docs.runwaize.com/docs/supervaizer-controller/job-configurator).

## Testing the Agent

The E2E tests play Studio: `tests/conftest.py` installs a throwaway Ed25519 key on the server and signs a workspace token per agent, because Supervaizer 2.0 fail-closes A2A and data-resource calls without one (local mode can bypass `/a2a` workspace tokens only under the documented local-mode rules).

```bash
just test

# Check agent health
curl http://localhost:8000/.well-known/health

# A2A discovery + unversioned agent card (flat supervaizer object)
curl http://localhost:8000/.well-known/agents.json
curl http://localhost:8000/.well-known/agents/hello-world-ai-agent_agent.json
```

## Configuration

### Environment Variables

Copy `.envrc_template` to `.envrc` and configure:

| Variable                  | Required | Description                     |
| ------------------------- | -------- | ------------------------------- |
| `SUPERVAIZE_API_KEY`      | No\*     | API key for Supervaize platform |
| `SUPERVAIZE_WORKSPACE_ID` | No\*     | Your workspace ID               |
| `SUPERVAIZE_API_URL`      | No\*     | Supervaize API URL              |
| `SUPERVAIZER_HOST`        | No       | Server host (default: 0.0.0.0)  |
| `SUPERVAIZER_PORT`        | No       | Server port (default: 8000)     |
| `SUPERVAIZER_PUBLIC_URL`  | No       | Public URL for callbacks        |

\*Required only when connecting to the Supervaize platform.

### Agent Configuration

Edit `supervaizer_control.py` to customize:

- Agent metadata (name, description, tags)
- Parameters and secrets
- Surfaces, actions and their handlers

## Cloud Deployment

This repo’s release path (`just deploy`) targets **Vercel**. **Railway** and **Render** are always-on alternatives: better for in-memory job / rule-checkpoint state (Vercel cold starts wipe that).

On every host you need the Studio vars from `.envrc_template`, plus a reachable HTTPS `SUPERVAIZER_PUBLIC_URL` so Studio can call the controller back.

### Deploy with Vercel

Vercel loads the FastAPI app from `main.py`. On each cold start, the app registers with Studio and loads the registered IDs for both agents before accepting requests. The controller uses its saved identity on every startup. [Vercel startup documentation](https://vercel.com/docs/frameworks/backend/fastapi#startup-and-shutdown)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Falain-sv%2Fsupervaize_hello_world)

1. Deploy via the button, or from a clone with the [Vercel CLI](https://vercel.com/docs/cli) (`vercel` for a preview, `vercel --prod` for production — same as their FastAPI guide).
2. In **Project Settings → Environment Variables**, add the values from `.envrc_template` for **Production**. Mark `SUPERVAIZE_API_KEY`, `SUPERVAIZER_API_KEY`, and `SUPERVAIZER_PRIVATE_KEY` as sensitive. Use `just vercel_add_env` to upload the values from your shell.
3. Keep the existing `SUPERVAIZER_SERVER_ID`, `SUPERVAIZER_API_KEY`, and RSA `SUPERVAIZER_PRIVATE_KEY` for an already registered controller. For a new controller, generate and save these values once. Supply a separate controller identity and callback URL for preview deployments that connect to Studio.
4. Set `SUPERVAIZER_PUBLIC_URL` to the stable HTTPS address that Studio can reach. Enable Vercel system environment variables so the runtime supplies `VERCEL=1`. Redeploy after changing the environment.
5. For production Studio, workspace authorization uses the existing Studio API URL and workspace slug. For another Studio deployment, copy the workspace authorization settings from **Developer → Environment variables**.
6. Check the startup logs for both Studio agent links. Confirm the controller responds at `/.well-known/health`. Start a job from Studio to verify workspace authorization.

Set `SUPERVAIZER_LOCAL_MODE=true` for `just vercel_dev` if you want to run without Studio registration. [Vercel local development](https://vercel.com/docs/frameworks/backend/fastapi#local-development)

### Deploy with Railway

Follow Railway’s [quick start](https://docs.railway.com/quick-start) and [Deploy a FastAPI app](https://docs.railway.com/guides/fastapi). This controller needs an explicit start command: `main.py` only exports `app` for ASGI hosts; Railway must run the Supervaizer process and listen on Railway’s `PORT` ([no start command](https://docs.railway.com/deployments/troubleshooting/no-start-command-could-be-found) / [build & start commands](https://docs.railway.com/builds/build-and-start-commands)).

**From GitHub** ([quick start → Deploy from GitHub](https://docs.railway.com/quick-start)):

1. Dashboard → **New Project** → **Deploy from GitHub repo** → select this repository → Deploy.
2. Open the service → **Settings → Networking → Public Networking** → **Generate Domain** ([public networking](https://docs.railway.com/guides/public-networking)). Note the `*.up.railway.app` host (`RAILWAY_PUBLIC_DOMAIN`).
3. **Variables** tab ([variables guide](https://docs.railway.com/guides/variables)): add the `.envrc_template` keys. Prefer reference variables for the public URL so you do not hardcode the domain ([variables reference](https://docs.railway.com/reference/variables)):

   ```text
   SUPERVAIZER_PUBLIC_URL=https://${{RAILWAY_PUBLIC_DOMAIN}}
   SUPERVAIZER_SCHEME=https
   SUPERVAIZER_HOST=${{RAILWAY_PUBLIC_DOMAIN}}
   SUPERVAIZER_PORT=443
   ```

   Seal `SUPERVAIZE_API_KEY` / `SUPERVAIZER_PRIVATE_KEY` if you want write-only values in the UI. Review and **Deploy** the staged variable changes.
4. **Settings → Deploy → Start Command** (override autodetection; Railpack may pick `python main.py` / `uvicorn`, which is wrong here):

   ```bash
   supervaizer start --host 0.0.0.0 --port $PORT
   ```

   With `uv.lock` present, Railway’s Python builder installs via **uv**; you normally do not need a custom build command. If install fails, set Build Command to `uv sync --frozen --no-dev`.
5. Open `https://$RAILWAY_PUBLIC_DOMAIN/.well-known/health`.

**From the CLI** ([quick start → CLI](https://docs.railway.com/quick-start) / [FastAPI CLI section](https://docs.railway.com/guides/fastapi#deploy-from-the-cli)), or the just recipes (`railway.toml` already sets the start command):

```bash
brew install railway          # https://docs.railway.com/guides/cli
just railway_login
just railway_init             # or: railway link
# put Studio vars in .env, then:
just railway_deploy           # domain + railway_add_env + railway_up
just railway_logs
```
### Deploy with Render

Deploy as a [Web Service](https://render.com/docs/web-services) (same shape as Render’s [FastAPI quickstart](https://render.com/docs/deploy-fastapi), but start Supervaizer instead of raw `uvicorn`). The service must bind `0.0.0.0` on `$PORT` (default `10000` on Render).

1. [Dashboard](https://dashboard.render.com) → **New → Web Service** → connect the GitHub repo ([deploy your own code](https://render.com/docs/web-services#deploy-your-own-code)).
2. Service form:

   | Field | Value |
   | --- | --- |
   | Language | **Python 3** |
   | Branch | `main` (or your deploy branch) |
   | Build Command | `uv sync --frozen --no-dev` — Render installs [uv](https://render.com/docs/uv-version) automatically when `uv.lock` is in the repo root. Fallback: `pip install .` |
   | Start Command | `supervaizer start --host 0.0.0.0 --port $PORT` |

3. Pin Python if needed: repo already has `.python-version`, or set `PYTHON_VERSION` to a fully qualified version ([Python version](https://render.com/docs/python-version)). Optional: `UV_VERSION` for a specific uv.
4. **Advanced → Health Check Path**: `/.well-known/health` ([HTTP health checks](https://render.com/docs/health-checks)).
5. **Environment** ([configure env vars](https://render.com/docs/configure-environment-variables)): add `.envrc_template` keys (Import from `.env` works if you paste `KEY=value` lines). After the first deploy, set:

   ```text
   SUPERVAIZER_PUBLIC_URL=https://<service-name>.onrender.com
   SUPERVAIZER_HOST=<service-name>.onrender.com
   SUPERVAIZER_SCHEME=https
   SUPERVAIZER_PORT=443
   ```

   Save, rebuild, and deploy so the new values apply.
6. **Deploy web service**. When the deploy is Live, hit `/.well-known/health` and the unversioned agent card.

Free plan web services spin down on idle — fine for demos; use a paid instance if Studio must reach the controller continuously.

After the service exists, set `RENDER_SERVICE_ID` in `.env` and use the CLI recipes ([Render CLI](https://render.com/docs/cli)):

```bash
brew install render
just render_login
just render_settings          # print build/start/health values
just render_services          # pick the service id → RENDER_SERVICE_ID
just render_deploy            # render deploys create --wait
just render_logs
```

### Release a new version (Vercel)

The tagged release path still targets Vercel:

1. Set the version in `pyproject.toml` (`uv version 1.3`) and `AGENT_VERSION` in `supervaizer_control.py`.
2. Merge the change into `main` and run `but pull`.
3. Run `just deploy`: it tags `v<version>` on `origin/main`, pushes the tag, then runs `vercel --prod`.

`just vercel_redeploy` redeploys the current version without a new tag.

## Troubleshooting

### Port already in use

Change the port in your environment or edit `supervaizer_control.py`:

```bash
export SUPERVAIZER_PORT=8001
supervaizer start
```

### Module not found

Ensure you've installed the package in editable mode:

```bash
uv pip install -e .
```

## Documentation

For comprehensive documentation, visit:

- [Quickstart Guide](https://docs.runwaize.com/docs/supervaizer-controller/quickstart)
- [Controller Setup Guide](https://docs.runwaize.com/docs/supervaizer-controller/controller-setup)
- [Cloud Deployment](https://docs.runwaize.com/docs/supervaizer-controller/deploy)
- [A2A Protocol Support](https://docs.runwaize.com/docs/supervaizer-controller/ref/2026_05_PROTOCOLS)

## License

This project is licensed under the [Mozilla Public License 2.0](LICENSE).
