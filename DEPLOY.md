# Deploying the backend

## Vercel (the project the API already runs in)

The web client deploys itself from `main` (Vercel project `nuvira-health`, root
directory `frontend`). The API lives in a separate project, `nuvira-api`, which
is **not** connected to this repository, so pushing does not redeploy it.

The repository is now connected to the `nuvira-api` project, so a push to
`main` builds and deploys the API. The project holds `SUPABASE_URL`,
`SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` and `GROQ_API_KEY`, so no value
is typed by hand. If a build does not start, open the project, Deployments, and
choose Redeploy on the newest commit. `vercel.json` at the repository root keeps the function
under the size limit by excluding tests, the web client and the mobile app.

Vercel's Python runtime is 3.12 or newer and allows 500 MB uncompressed per
function; this service is well under that.

`requirements.txt` is the runtime set and installs on 3.12. It used to be a full
`pip freeze` from 3.10 and could not install at all on 3.12: it pinned
`backports.asyncio.runner`, which refuses Python 3.12 and later.

Semantic retrieval is optional. `requirements-model.txt` adds `fastembed` and
`onnxruntime` (about 300 MB of native wheels); without them the retriever answers
from a BM25 index over the same chunks. That is the supported path on a host that
cannot install the model runtime, and `/health/ready` says which mode is in force
through `readiness_reason()`.

## Render


The service is one Python web process, and `render.yaml` describes it completely.

## The shortest path

1. Open <https://dashboard.render.com/blueprints> and choose **New Blueprint Instance**.
2. Pick the `abdo-sayed12/Nuvira` repository. Render reads `render.yaml`.
3. Render asks for the values marked `sync: false` in `render.yaml`. There are four:

   | Variable | Where to copy it from |
   | --- | --- |
   | `SUPABASE_URL` | Supabase, Project Settings, **API**, "Project URL" |
   | `SUPABASE_ANON_KEY` | same page, the **anon / public** key |
   | `SUPABASE_SERVICE_ROLE_KEY` | same page, the **service_role** key (server only, never in a client) |
   | `GROQ_API_KEY` | <https://console.groq.com/keys> |

   `SUPABASE_JWT_SECRET` is **not** required. If your project still signs user
   tokens with the legacy shared secret (HS256) rather than asymmetric keys,
   add it from Supabase, Project Settings, **API**, "JWT Settings". If you are
   not sure, leave it out: with `SUPABASE_URL` set, the backend verifies tokens
   against the project's published keys at
   `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`.

   The Supabase URL and anon key that were once committed in the mobile source
   are stale: that project ref no longer resolves, so copy the current ones
   from the dashboard rather than from git history.

4. Apply. The build installs 73 packages and takes a few minutes.
5. Open `https://<service-name>.onrender.com/health/ready`. It must answer
   `{"status":"ready"}`. If it answers 503, the index or `SUPABASE_URL` is
   missing; the log line says which.
6. Set `FRONTEND_ORIGIN` to the web client's address (for CORS) and redeploy.

## What the free plan does

- **It sleeps** after 15 minutes without traffic. The next request waits for a
  cold start, which re-downloads the 90 MB embedding model because the free plan
  has no persistent disk. Expect roughly 20 to 40 seconds on that first request.
- **512 MB of memory.** The service measures about 250 MB with the model and the
  index loaded, so there is room, but do not raise `EMBEDDING_THREADS` without
  measuring again.
- **No background workers.** Everything runs in the web process.

## Doing it by hand instead

Create a **Web Service**, connect the repository, and set:

- Runtime: **Python 3**
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn backend.api:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health/ready`
- `ENVIRONMENT=production`, plus the four values above.

## After the first deploy

The web client needs the same backend address: set `VITE_API_BASE_URL` to the
Render URL when you build the frontend, and set `FRONTEND_ORIGIN` on the backend
to the address the frontend is served from. CORS allows exactly that one origin.
