# ansible-hermes

Deploys the Hermes agents, their web UI and their memory service.
This repository holds the playbooks, a thin inventory and our values. The roles come from collections.

## What it deploys

| App | Role | Tag |
| --- | --- | --- |
| Hermes agents | `jacobpevans.hermes.hermes_agent` | `hermes_agent` |
| Watchdog of the agents' model access | `jacobpevans.hermes.fabric_watchdog` | `fabric_watchdog` |
| Forward proxy, the only way out for the agents | `jacobpevans.platform.squid` | `squid` |
| Web UI of the agents | `jacobpevans.hermes.hermes_ui_docker` | `hermes_ui_docker` |
| Hindsight memory service | `jacobpevans.hermes.hindsight_docker` | `hindsight_docker` |
| Hindsight export and restore drill | `jacobpevans.hermes.hindsight_bank_dr` | `hindsight_bank_dr` |

Parts of the agents run on their own: `hermes_crons` sets the scheduled jobs, `hermes_agent_logging` the log forwarding.

## Layout

- `playbooks/site.yml`: every play of the group. One app: `--tags <tag>`.
- `playbooks/recover-hermes-queue.yml`: empties a stuck task queue and sets it up again.
- `playbooks/agent-evals-nightly.yml`: scores the agents against their test cases.
- `inventory/`: which guests belong here, which agent runs on which guest, and our values in `group_vars/`. The loader comes from `homelab-contracts`.
- `requirements.yml`: the collections and their versions.
- `docs/`: how the agents run and what each scheduled job does.

The model registry belongs to `ansible-llm`; a run checks it out.

## Installation

Install the collections in the Nix development shell:

```sh
nix develop --command ansible-galaxy collection install -r requirements.yml -p .ansible/collections
```

## Usage

Semaphore runs this repository with one template per app, for example `hermes-agent`. For a dry run, start the template with `--check --diff`.

A run reads these environment variables:

- `BAO_ADDR`, `BAO_CACERT`, `BAO_TOKEN`
- `OPENBAO_APPROLE_*_ROLE_ID` and `_SECRET_ID` of the identities in `inventory/group_vars/all/`
- `PROXMOX_SUBDOMAIN`, `PROXMOX_SSH_KEY_PATH`, `TOFU_INVENTORY_PATH`, `TOFU_INVENTORY_S3_URI`

## Change it

Open a pull request against `main`. A change to a role belongs in its collection, a change to a value belongs here.

## Validate

```sh
nix develop --command env TOFU_INVENTORY_PATH="$PWD/tests/fixtures/inventory.json" PROXMOX_SUBDOMAIN=apps.example.test \
  ansible-playbook tests/verify_inventory.yml
nix develop --command python3 -m pytest -q
nix develop --command pre-commit run --all-files
```

The first command also checks out the model registry that the tests read.
