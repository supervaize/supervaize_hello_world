# Copyright (c) 2024-2025 Alain Prasquier - Supervaize.com. All rights reserved.
#
# This Source Code Form is subject to the terms of the Mozilla Public License, v. 2.0.
# If a copy of the MPL was not distributed with this file, you can obtain one at
# https://mozilla.org/MPL/2.0/.

# This is an example file.
# It must be copied / renamed to supervaizer_control.py
# and edited to configure your agent(s)

import os

import shortuuid
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from supervaizer import (
    Account,
    Agent,
    Parameter,
    ParametersSetup,
    Server,
)
from supervaizer.studio_login import DEFAULT_API_URL

import agent_billing
import agent_rules
from agent_billing import BILLING_CATALOG
from agent_configurator import CONFIGURATOR_SURFACE, CONFIGURE_ACTION, GREET_ACTION
from agent_dashboard import (
    ANALYTICS_SURFACE,
    DATASET_QUERY_ACTION,
    JOB_ANALYTICS_SURFACE,
)
from agent_data_resource import contacts_resource
from agent_profile import FULL_DESCRIPTION, INTRODUCTION
from agent_setup import SUGGEST_COUNT_ACTION, TEST_ACTION
from agent_contract import (
    CONTACT_ACTIONS,
    build_human_loop_registration,
    build_simple_agent_registration,
    handle_human_loop_action,
    handle_human_loop_surface,
    handle_simple_action,
    handle_simple_surface,
)

#### SIMPLE AGENT ####
agent_name = "Hello World AI Agent"
AGENT_VERSION = "2.2"  # keep equal to pyproject.toml; `just deploy` checks and tags it

# Define the parameters and secrets expected by the agent
simple_agent_parameters = ParametersSetup.from_list([
    Parameter(
        name="SIMPLE AGENT PARAMETER",
        description="Setup agent parameter in this workspace",
        is_environment=True,
    ),
    Parameter(
        name="SIMPLE AGENT SECRET",
        description="Setup agent secret in this workspace",
        is_environment=True,
        is_secret=True,
    ),
])


# Define the Agent
simple_agent: Agent = Agent(
    name=agent_name,
    id=shortuuid.uuid(f"{agent_name}"),
    author="Alain Prasquier <al1@supervaize.com>",  # Author of the agent
    version=AGENT_VERSION,
    description="This is a test agent",
    tags=["hello world", "ai agent"],
    parameters_setup=simple_agent_parameters,
    data_resources=[contacts_resource],
    registration=build_simple_agent_registration(AGENT_VERSION),
    introduction=INTRODUCTION,
    full_description=FULL_DESCRIPTION,
    billing_catalog=BILLING_CATALOG,
)


#### HUMAN-IN-THE-LOOP AGENT ####
human_loop_agent_name = "Human-in-the-Loop Agent"

human_loop_agent: Agent = Agent(
    name=human_loop_agent_name,
    id=shortuuid.uuid(human_loop_agent_name),
    author="Alain Prasquier <al1@supervaize.com>",
    version="1.0",
    description="Runs cases with a human approval step before each case completes.",
    tags=["hello world", "human in the loop", "approval"],
    registration=build_human_loop_registration("1.0"),
)


_TRUE_VALUES = {"1", "true", "yes", "on"}


def _vercel_private_key() -> RSAPrivateKey | None:
    if os.getenv("VERCEL") != "1" or (
        os.getenv("SUPERVAIZER_LOCAL_MODE", "").strip().lower() in _TRUE_VALUES
    ):
        return None

    # Validate before Server generates credentials. Vercel instances share one Studio identity.
    required = (
        "SUPERVAIZE_API_KEY",
        "SUPERVAIZE_WORKSPACE_ID",
        "SUPERVAIZER_PUBLIC_URL",
        "SUPERVAIZER_SERVER_ID",
        "SUPERVAIZER_API_KEY",
        "SUPERVAIZER_PRIVATE_KEY",
    )
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        raise RuntimeError(f"Vercel Studio registration requires {', '.join(missing)}")
    if len(os.environ["SUPERVAIZER_SERVER_ID"].strip()) <= 5:
        raise RuntimeError("Set SUPERVAIZER_SERVER_ID to a stable Studio server ID")

    try:
        key = load_pem_private_key(
            os.environ["SUPERVAIZER_PRIVATE_KEY"].encode(), password=None
        )
    except (ValueError, TypeError, UnsupportedAlgorithm):
        raise RuntimeError(
            "SUPERVAIZER_PRIVATE_KEY must be an unencrypted RSA PEM"
        ) from None
    if not isinstance(key, RSAPrivateKey):
        raise RuntimeError("SUPERVAIZER_PRIVATE_KEY must be an unencrypted RSA PEM")
    return key


vercel_private_key = _vercel_private_key()
supervaize_account: Account = Account(
    workspace_id=os.getenv("SUPERVAIZE_WORKSPACE_ID") or "dummy_workspace_id",
    api_key=os.getenv("SUPERVAIZE_API_KEY") or "dummy_api_key",
    api_url=(os.getenv("SUPERVAIZE_API_URL") or DEFAULT_API_URL).strip().rstrip("/"),
)

# Define the supervaizer server capabilities
sv_server: Server = Server(
    agents=[simple_agent, human_loop_agent],
    a2a_endpoints=True,  # Enable A2A endpoints
    supervisor_account=supervaize_account,  # Account from Supervaize
    private_key=vercel_private_key,
)


def _register_handlers(server: Server) -> None:
    for surface in ("job.start", "case.step.awaiting", CONFIGURATOR_SURFACE, ANALYTICS_SURFACE, JOB_ANALYTICS_SURFACE):
        server.register_surface(
            surface,
            handle_simple_surface,
            agent_slug=simple_agent.slug,
        )
    for action in (
        "job.start.preview",
        "job.start",
        "job.sync",
        "job.stop",
        "step.awaiting.submit",
        "artifact.get",
        # Replaces the SDK default resume handler, which only wakes an
        # in-process SDK Case gate; this agent keeps its gates in agent_rules.
        agent_rules.RESUME_ACTION,
        CONFIGURE_ACTION,
        GREET_ACTION,
        DATASET_QUERY_ACTION,
        SUGGEST_COUNT_ACTION.id,
        TEST_ACTION.id,
        *CONTACT_ACTIONS,
    ):
        server.register_action(
            action,
            handle_simple_action,
            agent_slug=simple_agent.slug,
        )

    server.register_surface(
        "job.start",
        handle_human_loop_surface,
        agent_slug=human_loop_agent.slug,
    )
    server.register_surface(
        "case.step.awaiting",
        handle_human_loop_surface,
        agent_slug=human_loop_agent.slug,
    )
    for action in ("job.start.preview", "job.start", "job.sync", "job.stop", "step.awaiting.submit"):
        server.register_action(
            action,
            handle_human_loop_action,
            agent_slug=human_loop_agent.slug,
        )


_register_handlers(sv_server)
# The rule checkpoint gate posts to Studio with the supervisor account.
agent_rules.account = sv_server.supervisor_account
agent_billing.account = sv_server.supervisor_account


# Expose the FastAPI app instance for deployment
app = sv_server.app


if __name__ == "__main__":
    # Start the supervaize server
    sv_server.launch(log_level="DEBUG")
