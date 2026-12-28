# Notes for Claude

## Beta accounts backend (handoff from JR, 2026-12-18)

The hosted-accounts code is in but switched off (no `BACKEND_URL` in `app/config.py`). When Reyes opens this
project, tell him once that JR left a handoff in `docs/BETA_HANDOFF.md`: it asks whether he got the domain and asks
him to create the Supabase and Resend accounts. The set-up steps are in `docs/BETA_BACKEND.md`. Never put the
Supabase secret key or the database password in the repository, in the app or in a commit.

Once the backend is live, delete this section.
