# Database schema and policies

The database lives in Supabase. Everything needed to recreate it is in
`migrations/`, in order:

| File | What it does |
| --- | --- |
| `0001_initial_schema.sql` | Creates `conversations`, `messages`, `feedback` and the optional `user_profiles`, with indexes and `updated_at` triggers. |
| `0002_row_level_security.sql` | Turns on Row Level Security for those tables, revokes anonymous access, and adds one policy per operation so a user can only reach their own rows. |

## Applying them

**In the dashboard (no tooling needed)**

1. Open your project at <https://app.supabase.com>.
2. Go to **SQL Editor**.
3. Paste `0001_initial_schema.sql`, run it, then paste `0002_row_level_security.sql` and run it.
4. Open **Table Editor** and confirm the four tables exist, each marked `RLS enabled`.

**With the Supabase CLI**

```bash
supabase link --project-ref <your-project-ref>
supabase db push
```

## What the tables are for

- `conversations` - one row per chat thread. The backend creates a row the first time a message is sent without a `conversation_id`.
- `messages` - one row per turn, `role` is `user` or `assistant`.
- `feedback` - one thumbs up/down per (user, message). The unique constraint is what makes the backend's upsert work.
- `user_profiles` - not read or written by the backend yet; created so profile work does not need a migration later.

## How the backend connects

The backend uses the **service role key**, which bypasses Row Level Security. RLS is still the thing that protects the data from a browser holding a normal user token: it is the only barrier if the anon key is ever used directly against these tables.

## Re-running

Both files are written to be re-runnable: tables use `if not exists`, policies are dropped before they are created. Re-running `0002` restores the policies if one was edited by hand.
