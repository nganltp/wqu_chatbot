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
