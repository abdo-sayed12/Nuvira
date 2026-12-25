# Deploying the backend

The service is a single Python web process. `render.yaml` in the repository root
describes it completely, so the shortest path is:

1. Open <https://dashboard.render.com/blueprints> and choose **New Blueprint Instance**.
2. Pick the `abdo-sayed12/Nuvira` repository. Render reads `render.yaml`.
3. Render asks for the values marked `sync: false`. Paste these five from your
   `.env`:

   | Variable | Where it comes from |
   | --- | --- |
   | `SUPABASE_URL` | Supabase, Project Settings, API |
   | `SUPABASE_ANON_KEY` | same page, the `anon` key |
   | `SUPABASE_SERVICE_ROLE_KEY` | same page, the `service_role` key |
   | `SUPABASE_JWT_SECRET` | same page, JWT Settings |
   | `GROQ_API_KEY` | Groq console |

4. Apply. The first build installs 73 packages and takes a few minutes.
5. When it is live, open `https://<service-name>.onrender.com/health/ready`. It
   must answer `{"status":"ready"}`. If it answers 503, the index or the
   Supabase URL is missing.
6. Set `FRONTEND_ORIGIN` to the web client's address (for CORS) and redeploy.

## What the free plan does

- **It sleeps.** After 15 minutes without traffic the service stops, and the
  next request waits for a cold start. That cold start downloads the 90 MB
  embedding model again, because the free plan has no persistent disk, so the
  first request after a sleep takes roughly 20 to 40 seconds.
- **512 MB of memory.** The service measures about 250 MB with the model and
  the index loaded, so there is room, but do not raise `EMBEDDING_THREADS`
  without measuring again.
- **No background workers.** Everything runs in the web process, which is how
  this project is built anyway.

## Doing it by hand instead

If you would rather not use the blueprint: create a **Web Service**, connect
the repository, set

- Runtime: **Python 3**
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health/ready`

and add the same environment variables, with `ENVIRONMENT=production`.
