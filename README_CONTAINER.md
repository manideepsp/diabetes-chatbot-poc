Containerization notes

Overview
- This repository contains a Flask-based Diabetes Chatbot API in `CODE/app.py` and supporting modules.
- The repo is prepared for containerization; the container image runs the Flask API and expects Qdrant and Postgres to be reachable externally via environment variables.

How the container is designed
- The Dockerfile installs Python dependencies and copies the project to `/app`.
- `PYTHONPATH` is set to include `/app/CODE` and `/app/src` so imports like `from chatbot...` and `from db...` work without modifying the code.
- The image does NOT start Qdrant or Postgres; those services should be provided externally. Use a managed Qdrant/DB or a separate container if desired.

Build and run
- Build locally:

```powershell
# From repository root (Windows PowerShell)
docker build -t diabetes-app:local .
```

- Run with environment variables (recommended to use a `.env` file):

```powershell
# Example using docker run (pass env values or use --env-file .env)
docker run --rm -p 5000:5000 \
  -e QDRANT_URL="https://your-cluster-url.qdrant.cloud" \
  -e QDRANT_API_KEY="<your-api-key>" \
  -e QDRANT_COLLECTION="interventions" \
  -e POSTGRES_HOST="host" -e POSTGRES_DB="diabetes-poc" \
  -e POSTGRES_USER="postgres" -e POSTGRES_PASSWORD="password" \
  diabetes-app:local
```

- Or use docker-compose (reads `.env`):

```powershell
docker compose up --build
```

Quick checks (after container starts)
- Check config inside the container image:

```powershell
# run check_config inside the container
docker run --rm -e QDRANT_URL=https://x -e QDRANT_API_KEY=key diabetes-app:local \
  python src/scripts/check_config.py
```

Notes & suggestions
- If you want the container to bring up local Qdrant and Postgres for dev, I can add commented service definitions to `docker-compose.yml` that you can enable.
- The app imports heavy ML libs (sentence-transformers / torch) at startup. If you plan to run the container on a small machine or want faster startup without those libs, I can adapt the code to lazily import them when used.
- For production, pass secrets via environment variables or secret management; do not bake API keys into images.

Next steps I can take
- Add optional `docker-compose` services for local Qdrant/Postgres for development.
- Modify the code to lazy-load heavy ML libs so the API health endpoint works even if ML deps are unavailable (useful for smoke testing).
- Build and run the image here and run the smoke test against the container (if you want me to run these on your environment now).