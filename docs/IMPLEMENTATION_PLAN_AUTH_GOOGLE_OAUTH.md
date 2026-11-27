# Implementation Plan — Google Institutional Sign-In & Reactive Navbar

**Status:** Approved for implementation.

## Confirmed decisions

- Google sign-in is limited to active registered institutional roles: `cooperative`, `processor`, `feed_mill`, and `admin`. `farmer` accounts are not eligible; the Farmer PWA remains zero-login.
- Route after sign-in by the MilkShield role: `processor`, `cooperative`, and `admin` go to `/dashboard`; `feed_mill` goes to `/verify`.
- Invalid Google ID token and `email_verified != true` return `401`.
- Unknown, inactive, or non-institutional account returns `403`.
- Missing backend `GOOGLE_CLIENT_ID` returns `503`. The frontend button is disabled with a configuration hint when its public client ID is missing.

## Goal and invariants

1. Make operator identity reactive in the shared navigation shell without a reload. The same-tab custom auth event covers `sessionStorage` mutations; a `storage` listener covers browser storage notifications. On mount and when a session appears, hydrate through the existing authenticated `GET /api/v1/auth/me`.
2. Display the MilkShield identifier and role badge with a working `Sign Out` action. Sign out removes MilkShield tokens, publishes the auth-state change, and routes to `/login`.
3. Add Google authentication without registration/provisioning. Only the verified Google email is used to find an existing active institutional MilkShield account. Role and tenant scope always come from that database record and the existing `AuthService.issue_token_pair`.
4. Never store or log the Google ID token. Only the existing MilkShield access/refresh pair remains in tab-scoped `sessionStorage`.
5. Do not change Farmer PWA anonymous scan payloads, `device_client_id`, `union_id`, IndexedDB queue contents, or zero-PII behavior. Existing dashboard and passport role guards remain authoritative.

## Module boundaries and interfaces

### Backend `auth`

- Add optional `Settings.google_client_id: str = ""` from `GOOGLE_CLIENT_ID`.
- Add a strict `GoogleLoginRequest` contract containing `id_token`.
- Add a small `google_identity` verifier adapter around `google.oauth2.id_token.verify_oauth2_token`. Inject the verifier at the route boundary so pytest can replace it without network calls.
- `POST /api/v1/auth/google` checks server configuration, verifies the token's signature/issuer/expiry/audience against the configured client ID, and requires `email_verified is True`.
- Normalize the verified email with `strip().lower()`. Delegate to the existing repository lookup and permit only active `cooperative`, `processor`, `feed_mill`, or `admin` users. Do not accept role, org, union, or scope values from Google claims.
- Return the existing `TokenPair` schema, including the user created from the MilkShield record. Preserve tenant scoping in the JWT and all current protected-route dependencies.
- Map verifier transport failures and missing configuration to `503`; invalid token/unverified email to `401`; missing, inactive, or disallowed account to `403`.

### Frontend auth state and operator navigation

- Extend `frontend/src/lib/api/auth.ts` with a Google token exchange through `requestJsonWithSchema`, using the existing `TokenPairSchema` and the same session storage writer as password login.
- Publish one shared auth-state event after successful session storage and after clearing. Keep refresh behavior and token scope unchanged.
- Add `AuthProvider` / `useAuth` under `frontend/src/components/auth/`. It reads the cached user immediately, subscribes to the auth event and `storage`, and validates an existing token with `GET /api/v1/auth/me`. A `401` clears the session; offline/network failures preserve only the cached identity and never fabricate one.
- Extract the top navigation from `frontend/src/app/layout.tsx` into a client `OperatorNavigation` component. It renders Sign In when anonymous, or the MilkShield identifier, role, and Sign Out when authenticated. Sign Out clears first, then redirects to `/login`.
- Use Google Identity Services via `next/script`, loaded only when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set. Keep the primary password login available. An unset public ID renders a disabled Google button and a clear configuration hint.
- Reuse a single role-to-destination decision: dashboard roles to `/dashboard`, feed-mill role to `/verify`. An unsupported role is cleared and receives the existing operator-access error state.
- Pass the same client ID through `.env.example` and the frontend Docker build/runtime configuration; pass `GOOGLE_CLIENT_ID` to the backend container. No client ID is hardcoded.
- Match the established slate/white/emerald visual tokens and keep all new navigation and login controls at least 52px high.

## Planned file map

| Area | Files |
|---|---|
| Backend config/contracts | `backend/app/core/config.py`, `backend/app/modules/auth/schemas.py`, `backend/pyproject.toml` |
| Backend identity/auth flow | `backend/app/modules/auth/google_identity.py` (new), `backend/app/modules/auth/router.py`, `backend/app/modules/auth/service.py` |
| Backend tests | `backend/tests/test_auth.py` |
| Frontend contracts/session | `frontend/src/types/api.ts`, `frontend/src/lib/api/auth.ts` |
| Frontend shared UI | `frontend/src/components/auth/AuthProvider.tsx` (new), `frontend/src/components/layout/OperatorNavigation.tsx` (new), `frontend/src/app/layout.tsx`, `frontend/src/app/login/page.tsx` |
| Frontend tests | `frontend/tests/unit/auth-navigation.test.ts` (new), `frontend/package.json`, `frontend/package-lock.json` |
| Runtime configuration | `docker-compose.yml`, `.env.example` |
| Architecture/UI records | `docs/ARCHITECTURE.md`, `docs/UI_SPEC.md`; append verified outcome and remaining configuration needs to `docs/DEV_RECORD.md` after implementation |

`google-auth` is the requested backend verification dependency. A DOM-only `jsdom` dev dependency is planned so Vitest can mount the real navigation component and assert its live state; it is not included in production bundles.

## Authentication sequence

```mermaid
sequenceDiagram
    autonumber
    actor Operator
    participant Login as Login UI / Google Identity Services
    participant Auth as MilkShield Auth API
    participant Verify as Google ID-token verifier
    participant Users as MilkShield user repository
    participant Store as Tab sessionStorage + auth event
    participant Nav as Shared operator navbar

    Operator->>Login: Choose Google sign-in
    Login->>Auth: POST /api/v1/auth/google {id_token}
    Auth->>Verify: Verify signature, issuer, expiry, audience
    Verify-->>Auth: Verified email and email_verified claim
    Auth->>Users: Lookup normalized email and check active institutional role
    Users-->>Auth: Existing MilkShield role and tenant scopes
    Auth-->>Login: Standard TokenPair with database-derived user
    Login->>Store: Store MilkShield tokens only
    Store-->>Nav: Publish auth-state event
    Nav-->>Operator: Show identifier, role badge, and Sign Out
    Nav->>Auth: GET /api/v1/auth/me with access token
    Auth-->>Nav: Revalidated user and scopes
    Operator->>Nav: Sign Out
    Nav->>Store: Clear tokens and publish auth-state event
    Store-->>Nav: Anonymous state
    Nav-->>Operator: Show Sign In and route to /login
```

## Verification plan

### Backend pytest

- Valid verified token for a seeded processor (case-insensitive email): `200`, standard access/refresh token pair, correct database role/scope, and successful `/api/v1/auth/me`.
- Valid verified token for an existing feed mill: `200`, role/scope preserved; no Google role claims are trusted.
- `email_verified=false` and invalid/expired token: `401`.
- Unknown email, inactive user, and registered `farmer` account: `403`.
- Missing `GOOGLE_CLIENT_ID` and verifier transport failure: `503`.
- All Google verifier cases use an injected fake verifier; tests must make no external Google request.
- Existing password login, JWT verification, route RBAC, tenant scoping, and anonymous farmer scan/zero-PII tests remain unchanged and pass.

### Frontend Vitest

- Mount the actual shared navigation in jsdom and confirm anonymous state shows Sign In only.
- Execute the same session-storage writer used by password/Google login; without reloading, assert that the identifier, role badge, and Sign Out render.
- Clear the session; assert that navigation immediately reverts to Sign In and removes the authenticated badge.
- Confirm initial token hydration requests `/api/v1/auth/me`, a `401` clears state, and a network failure does not invent or replace an identity.
- Confirm missing Google client ID keeps the Google action disabled and exposes the configuration hint.

### Release commands

Run `./.venv/bin/pytest backend/tests -v`, `./.venv/bin/ruff check backend`, `npm --prefix frontend run typecheck`, `npm --prefix frontend test`, and `npm --prefix frontend run build`. For the UI change, verify navigation/login at `390x844` and `1280x800`; check console errors, role-specific destinations, and that no scan contract or farmer PII field changed.

## Approval

The user approved this plan before application code and dependency changes began.
