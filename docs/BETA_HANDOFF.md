# Beta backend: handoff to Reyes

From JR, 18 December 2026. Written up by Claude at JR's request.

Reyes, the code for hosted accounts is on my `digmart` branch (`chris-gooding/project-archive`), built on your
0.9.34 and numbered 0.9.35. It is **switched off**: with no server address in the build, the app behaves exactly as
0.9.34 does. Turning it on needs a few accounts that only one of us can create. I'd like you to own them.

## What I need from you

1. **Did you get a domain?** If yes, which one? If not, please register one (for example `digmart.com`, about
   $10–15 a year). Nothing else below can go live without it: the confirmation emails must come from our own domain.
2. **One shared mailbox for all our sign-ups**, so every account belongs to the project and not to one of us
   personally. Google Workspace is not free as far as we know (check the current price). A free way to get the
   same result: a plain Gmail account for the project, plus Cloudflare Email Routing on the domain so
   `admin@<domain>` forwards to it. Use `admin@<domain>` for everything below.
3. **Sign up for Supabase** (free plan) with that address and create one project in a US region.
   It holds the database, the sign-ins and the report files.
4. **Sign up for Resend** (free plan: 3,000 emails a month, 100 a day) with that address and verify the domain.
   It sends the confirmation and password-reset emails.
5. **Follow `docs/BETA_BACKEND.md`** from step 2. It is about 30 minutes: run one SQL file, switch on email
   confirmation, paste Resend's details, publish one small web page, put two values in `app/config.py`.
6. **Tell me when it's up**, and send me the project address and the publishable key (both are safe to share;
   they ship inside the app). Keep the secret key and the database password to yourself, in a password manager.

## What is already done

- Database tables and rules: `backend/supabase/migrations/`. Tested against a real Postgres.
- The app side: invite code and email confirmation at sign-up, sign-in, forgot password, offline start from the
  cached account, reports and crash logs uploaded. `app/core/backend.py`, `app/core/account.py`, `app/ui/onboarding.py`.
- Admin tool for invite codes, users, reports and backups: `python -m tools.beta.admin`.
- The page our email links land on: `backend/site/index.html`.
- Tests: `tests/test_backend_sql.py`, `tests/test_beta_accounts.py`. The whole suite passes.

## What has not been done

- **Nothing has run against a real Supabase project.** The app side is tested against a stand-in server and the SQL
  against plain Postgres with stand-ins for Supabase's own parts. Expect small fixes on first contact, most likely
  in the wording of server errors and in the email-link page.
- **Not tried on Windows or in a packaged build.** Sign-in tokens go in the credential vault (Keychain / Windows
  Credential Manager) like the engine's key.
- Server calls on the sign-up and sign-in pages wait on the main thread (a wait cursor shows, up to 15 seconds on
  a dead connection). Fine for a beta; worth moving to a worker later.
- Deleting an account only files a request (`delete_requested_at`); one of us removes the user in the dashboard.
- No billing, no plan checks. `profiles.plan` is `beta` for everyone and the app only reads it.

## Decisions JR made

- Supabase + Resend, free plans, for the beta. At 1.0 the database is exported as standard SQL and moved or upgraded.
- Invite codes are one-time. Email confirmation is required (it will also be the login for the future website).
- We collect crash logs and bug reports from beta users. The sign-up page says so, and a setting turns crash logs off.
- Builds stay local, not through GitHub Actions.

## Flags

⚑ Attorney: terms of service and privacy policy before the first outside user registers. We will hold emails,
names, install ids and logs. The sign-up page already says "By continuing you agree to the Terms of Service and
Privacy Policy", and those documents don't exist yet.
