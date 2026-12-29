# WQU on the Recall Quest EC2 host

Run from the checkout root on Linux with Docker Compose. Use a private directory
owned by UID 1000. Keep .env.production outside Git with mode 600 and set
OPENAI_API_KEY there. Only the backend needs this key.

The API runs as UID 1000 on host loopback port 8000. Keep this port private.
The existing Cloudflare tunnel for api-wqu.nganltp.com should forward to
http://127.0.0.1:8000 on the same host. Run only one origin for that tunnel.
Only trusted local processes should have access to this port because the API
accepts CF-Connecting-IP from loopback for quotas.

## Initial setup

Create data/ and restore the offline OpenAI Qdrant snapshot into data/qdrant/
(meta.json and collection/). Alternatively put the reviewed Help Center snapshot
in data/wqu_help_raw/documents/help and run the indexing command below.
The SQLite history and quota database starts empty on a new host.

    sudo docker compose -f deploy/compose.yaml build api
    # Only for a new index without a snapshot. Replaces the selected collection.
    sudo docker compose -f deploy/compose.yaml run --rm api python -m wqu_chatbot.reindex_help

## Deploy or update

Sync the tracked backend source, pyproject.toml, .dockerignore and deploy/
without overwriting data/ or .env.production. From the application root run

    sudo docker compose -f deploy/compose.yaml up -d --build --wait api
    curl -fsS http://127.0.0.1:8000/health
    curl -fsS https://api-wqu.nganltp.com/health

Health verifies HTTP availability. Test a chat to verify retrieval and generation.
Use a single worker. Stop the api service before replacing or rebuilding the
local Qdrant store. Back up data/ while stopped before migrations.
To roll back, restore the previous source and rebuild. To stop WQU alone run

    sudo docker compose -f deploy/compose.yaml stop api

## Cloudflare connector

On the Mac with SSH alias recall-quest, run `python3 deploy/install_tunnel.py`
once. At the hidden prompt paste the command copied from the Docker tab of
the wqu-chatbot tunnel. Only the token is extracted. The script checks the
tunnel ID, installs the credential on EC2 with mode 0400 for UID 65532,
starts the connector and tests the public health and chat endpoints.
The test consumes one question. Never commit the credential.
To restart an existing connector, use the following command on EC2.

    sudo docker compose -f deploy/compose.yaml up -d --no-deps tunnel

## Production CI/CD

A main push or manual main run deploys Pages and the EC2 API after checks.
Both jobs verify the full commit via /revision.txt and /health respectively.
GitHub needs CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN (Pages Edit),
TS_CLIENT_ID and TS_AUDIENCE. Tailscale OIDC trusts only the WQU main push
subject. Set the GitHub Actions repository secret `EC2_TAILSCALE_IP` to the
Ubuntu host's IPv4 address from `tailscale ip -4`. The SSH helper checks
the local address independently using the same command. Update the secret
and tailnet policy if the address changes.

Grant tag:wqu-ci TCP 22 to that host only, excluding tagged nodes
from any allow-all rule.

The runner creates a disposable SSH key. OpenSSH accepts that key only for
wqu-deploy from the authenticated Tailscale tag. It pins the host key and
forces a single command. Review the scripts and install once on the Ubuntu
host with sudo bash deploy/install-ci.sh. Keep another admin session available.
The host needs git, jq, curl, flock, Docker Compose, sudo and Tailscale.
Only trusted maintainers should have push access to main.

The host clones current public main in a temporary directory. It builds the
candidate there, checks import, retags the previous image as rollback and
recreates only api. Failed startup or local revision checks restore the previous
image. A failed public verification reports an error without changing the tunnel.
Host Compose, host scripts, secrets and data stay in place and require separate
review for infrastructure changes. The source copy under ~/wqu-chatbot/src
is not the deployed version indicator. Check /health or .deployed-revision.

The exact GitHub OIDC subject for this repository is
`repo:nganltp@35791471/wqu_chatbot@1326212037:ref:refs/heads/main`.
It includes repository and owner IDs. Do not replace the main ref with a wildcard.
