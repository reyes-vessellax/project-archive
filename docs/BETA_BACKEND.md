# Beta backend: set-up and running it

The beta backend is one Supabase project (database, sign-ins, report files) and one Resend account (sends the
emails). Both are free at beta size. This is the whole set-up, in order. Who does it and why: `docs/BETA_HANDOFF.md`.

Free-plan limits worth knowing (checked 18 December 2026; they change, so look again before relying on them):

| Service | Free plan | What it means for us |
|---|---|---|
| Supabase | 500 MB database, 50,000 monthly users, 1 GB files, 2 projects | Far more than a beta needs |
| Supabase | **No automatic backups** | Run the backup in "Backups" below, weekly at least |
| Supabase | **Pauses after 1 week with no activity** | `admin ping` on a schedule, or resume it in the dashboard |
| Supabase's own email | Team addresses only, 2 an hour | Useless for real users: Resend is required, not optional |
| Resend | 3,000 emails a month, 100 a day | Fine for invite-only sign-ups |

## 1. Before you start

- A domain we own, and a mailbox on it (for example `admin@<domain>`) that both of us can read.
- A password manager entry for this project. Four secrets will go in it: the Supabase login, the Supabase
  **secret key**, the **database password**, and the Resend API key. None of them ever goes in git, in the app,
  or in a chat.

## 2. Supabase: create the project and the tables

1. Sign up at supabase.com with the shared address. Create an organization, then a project: any name, a
   generated database password (save it), a **US region**.
2. Open **SQL Editor**, paste the whole of `backend/supabase/migrations/20261218000000_beta_accounts.sql`, run it.
   It should finish with no errors. It is safe to run twice.
3. Check **Table Editor**: `invite_codes`, `profiles`, `devices`, `reports` exist, each marked "RLS enabled".
   Check **Storage**: a private bucket named `reports`.

## 3. Resend: the email sender

1. Sign up at resend.com with the shared address. **Domains → Add domain**, and add the DNS records it shows at
   the domain's registrar. Wait until it says verified.
2. **API Keys → Create**, "sending access" only. Save it.
3. In Supabase: **Authentication → Emails → SMTP Settings → Enable custom SMTP**:
   host `smtp.resend.com`, port `465`, user `resend`, password = the Resend API key,
   sender `no-reply@<domain>`, sender name `DigMart`.
4. **Authentication → Rate Limits**: emails per hour is 30 after custom SMTP is on. Raise it before sending a
   batch of invites.

## 4. Supabase: sign-in settings

1. **Authentication → Sign In / Providers → Email**: "Confirm email" **on**. Minimum password length **10**
   (the app enforces the same). Leave other providers off.
2. Publish `backend/site/index.html` somewhere static and free (Cloudflare Pages or GitHub Pages) at the domain,
   for example `https://account.<domain>/`. Fill in `BACKEND_URL` and `BACKEND_KEY` at the top of its script first.
3. **Authentication → URL Configuration**: Site URL = that address. Add the same address under Redirect URLs.
   Without this, the link in the email confirms the address but then lands on a dead page.
4. **Authentication → Emails → Templates**: reword "Confirm signup" and "Reset password" in our voice. Keep the
   `{{ .ConfirmationURL }}` link in each.

## 5. Point the app at it

**Project Settings → API Keys** shows the project URL and two keys.

- The **publishable** key (older projects call it `anon`) goes in the app. It is safe to ship.
- The **secret** key (older: `service_role`) bypasses every rule. It is for the admin tool on our own machines only.

In `app/config.py`, set the defaults:

```python
BACKEND_URL = os.environ.get("DIGMART_BACKEND_URL", "https://<project>.supabase.co")
BACKEND_KEY = os.environ.get("DIGMART_BACKEND_KEY", "<publishable key>")
```

To try it without changing the file, set those two environment variables and run `python -m app.main`.
With both empty, the app is local-only and none of this code runs.

## 6. First test, start to finish

```
export DIGMART_BACKEND_URL=https://<project>.supabase.co
export DIGMART_ADMIN_KEY=<secret key>            # this shell only; never in a file in the repo
python -m tools.beta.admin invite 2 --note "first test"
```

1. Start the app with `DIGMART_BACKEND_URL` and `DIGMART_BACKEND_KEY` (publishable) set, and a fresh data folder
   (`PROJECT_ARCHIVE_DATA=/tmp/digmart-beta-test`).
2. Sign up with one code. The confirmation email should arrive from `no-reply@<domain>` within a minute.
3. Click the link: the page says "Email confirmed". Back in the app, "I've confirmed it — continue".
4. Try the same code again with another email: refused.
5. Settings → Advanced → Send a report. Then `python -m tools.beta.admin reports` shows it, and `fetch <id>` downloads it.
6. `python -m tools.beta.admin users` shows the account, one device, one report.
7. Sign out, "Forgot your password?", follow the email, set a new one, sign in.

Anything that doesn't match: note the exact message and the step. The likeliest places are listed under
"What has not been done" in `docs/BETA_HANDOFF.md`.

## Running the beta

```
python -m tools.beta.admin invite 10 --note "Houston DJs" --days 30
python -m tools.beta.admin invites
python -m tools.beta.admin users
python -m tools.beta.admin disable someone@example.com      # enable undoes it
python -m tools.beta.admin reports                          # then: fetch <id>
```

Codes look like `DIG-ABCD-EFGH-JKLM`. People can type them in any case, with or without the dashes. One code makes
one account. A switched-off account is signed out the next time its app checks in (within seconds of starting).

To remove someone completely: **Authentication → Users** in the dashboard, delete the user. Their profile,
devices and reports go with them; the invite row keeps the email it was used by.

## Backups

The free plan keeps none, so we keep our own.

- **Quick, any time:** `python -m tools.beta.admin backup` writes every table of ours to one dated JSON file.
  It does not include the sign-in data (password hashes), which lives in Supabase's own tables.
- **Complete, weekly:** a standard dump with the database password, from **Project Settings → Database →
  Connection string**:

  ```
  pg_dump "postgresql://postgres:<database password>@db.<project>.supabase.co:5432/postgres" \
      --schema=public --schema=auth --no-owner -f digmart-beta-$(date +%Y%m%d).sql
  ```

  That file is also how the users move at 1.0: it restores into any Postgres, hashes included, so nobody has to
  re-register.

Keep backups somewhere private. They contain every user's email.

## Keeping a free project awake

A project with no activity for a week is paused; nothing is lost, and "Restore" in the dashboard brings it back.
Real beta traffic keeps it awake. For quiet weeks, run `python -m tools.beta.admin ping` on a schedule from a
machine that is on (a weekly cron job or Task Scheduler entry is enough).

## How the pieces protect the data

- The app carries only the publishable key. Row-level security on every table means a signed-in user reads and
  writes their own rows and nothing else; a user cannot change their own `plan` or `disabled`.
- Invite codes can't be read or listed by the app at all. It may only ask "is this code usable?".
- Redeeming a code happens inside the database, in the same transaction that creates the user, with the row
  locked: two people racing for one code get one account between them.
- Report zips go to a private bucket, each user into a folder named with their own id. They hold the tail of the
  app and engine logs and the settings, with passwords, keys and tokens masked (`app/core/report.py`).
- On the user's machine: the password is never stored (only a salted hash for offline sign-in), and the sign-in
  token is in the OS credential vault.
