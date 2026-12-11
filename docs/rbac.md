# Authentication and authorization design

Current verification: see [verification record](verification.md). Authentication remains
unchanged; complaint and RAG APIs now enforce the same role permissions.

The authoritative role matrix is `backend/app/modules/auth/permissions.py`. `/auth/me`
returns the current database user's role and permissions; frontend routing and navigation
consume that response. `features/auth/routes.ts` maps URLs to permission identifiers;
it contains no second role matrix. Unknown permissions, including `send_email`, deny all.

## Session and password handling

Passwords use salted scrypt (N=131072, r=8, p=1). Session tokens have 256 bits of
randomness. Only SHA-256 token digests are persisted; raw tokens are delivered in
HttpOnly, SameSite=Strict cookies scoped to /api. Cookies are Secure whenever APP_ENV
is not development. Tokens expire absolutely after SESSION_SECONDS; they are not JWTs
and require no signing secret. Logout revokes the current token and deletes its cookie.
Role/activation/password changes revoke every session for the affected account. Every
authorized API request reads the user from the database; role claims are not trusted
from a browser or request body. Login replaces an existing browser session token.

State-changing requests (including login) require an allowed Origin and the custom
X-Requested-With: Apcotex header. CORS allows explicit origins with credentials. Use a
same-origin reverse proxy in production; Vite proxies /api to FastAPI during development.
Five failed attempts lock an existing account for 15 minutes. Unknown-user verification
performs a dummy password hash check. Add ingress/IP throttling before internet exposure;
the current lockout is per account and does not replace distributed abuse prevention.

## Administration

Bootstrap uses interactive getpass, no default credentials or public registration.
A PostgreSQL advisory transaction lock prevents concurrent bootstrap creation; once an
Admin exists, bootstrap refuses. Admin Settings can list/create accounts, assign any
of the three roles, activate/deactivate and reset passwords. An Admin cannot change
their own account; another Admin must do so. There is no self-service password recovery,
MFA, identity-provider integration or forced first-login password change yet. Share
initial/reset passwords via an approved secure channel.

## Application boundaries

All application routes require a valid authenticated session. ProtectedRoute prevents
direct URL access independently of navigation. Reports and Analytics are separate
routes. Admins and Quality Managers can open Reports and download case PDFs.
Quality Officers can use Analytics, submit investigations for approval, and view case history.
Managers access review details at `/approvals/:id`; officers use `/complaints/:id`.
Customer-email composition was removed for every role.
The browser refreshes identity on focus and every 60 seconds; API 401 responses clear
the cached identity immediately. An unavailable auth service blocks protected routes.

Complaint, evidence, communications, report and generation APIs are implemented.
Officers mutate investigations; Managers approve packages through separate review
endpoints and read associated context in approvals. Admin can manage settings/jobs
and reports but cannot mutate or inspect raw investigations through source APIs.
Cases, original files, email metadata and decisions are backend-persisted. Version
checks and state transition rules supplement permissions on every case mutation.
See [API integration](api-integration.md) for the implemented business endpoints.

## Files changed

New backend files: auth/{models,permissions,security,dependencies,schemas,router,bootstrap}.py,
auth/**init**.py; tests/test_auth.py and tests/run_postgres.py.
New database revision: migrations/versions/0001_auth.py.
New frontend files: features/auth/{AuthProvider,LoginPage,ProtectedRoute,UserManagement}.tsx,
features/auth/routes.ts, features/auth/auth.test.tsx and styles/auth.css.
Updated backend: main.py, core/config.py, .env.example, pyproject.toml and migration env.py.
Updated frontend: App, AppLayout, WorkspaceProvider, API client, Vite config, .env.example,
dashboard, complaint table, investigation detail, reports, chat, settings and report studio.
The former persona-switching App tests were replaced with authenticated route tests.
README and architecture/workflow documentation now reference this auth phase.

Reference: [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/) and
[Python scrypt](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt).
