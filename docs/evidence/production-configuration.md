# Production Configuration Verification

## Configuration behavior

When `DJANGO_DEBUG=0`, Django requires an explicitly configured `DJANGO_SECRET_KEY`. The value must be at least 50 characters long and contain at least 16 distinct characters. Missing, short, or low-diversity values stop settings initialization instead of falling back to the local development secret.

Production also requires an explicitly configured, non-empty `POSTGRES_PASSWORD`. The local fallback value `opsdesk_local_only` is rejected when `DJANGO_DEBUG=0`.

The session and CSRF cookie `Secure` settings remain enabled whenever `DEBUG` is false. Local development defaults remain available when `DJANGO_DEBUG=1`, including the local-only secret and PostgreSQL fallback used by the Compose development workflow. `.env.example` is documented for local development only.

## Verified results

Five focused configuration tests were added and passed (**5/5**) in the Codex environment. They cover missing production settings, weak secret keys, rejection of missing/blank/local-fallback database passwords, valid production values and Secure cookies, and preservation of local defaults.

The following later Docker-backed results were verified on **20 December 2026**:

- Full PostgreSQL-backed backend suite — **81/81 passed**.
- Django system check — passed.
- `makemigrations --check --dry-run` — reported no changes.

The final 81-test backend result is separate from the earlier historical 76-test Phase 4 result recorded in [`phase-4-user-management.md`](phase-4-user-management.md). It reflects the later complete backend suite after production-configuration hardening.

## Work still pending

- No successful hosted GitHub Actions run is established.
- Public repository publication is pending.
- No public deployment, production host, production secret store, or production PostgreSQL service is established or verified.
- These checks verify settings behavior; they do not certify a production deployment or its operational security.
