# MedotiX configuration and deployment

Use the local emulators for assessment or any workflow that changes records. The [live demo](https://medotix.fastapicloud.dev) runs on FastAPI Cloud Hobby with Firebase Spark. For a separate hosted installation, complete sections 6 and 7, follow the FastAPI Cloud instructions, then see section 10. Sections 8 and 9 describe an alternative Azure deployment.

## 1. Prepare a machine

Install [Python 3.12](https://www.python.org/downloads/), [Node.js](https://nodejs.org/), a [JDK](https://adoptium.net/) version 21 or newer and [Git](https://git-scm.com/). Chrome is needed for the optional browser checks. The Windows build used Python 3.12.14, Node 24.14.1, Firebase CLI 15.37.0 and JDK 25. Initial package and emulator downloads need internet access.

Work from the directory containing `medotix`, `firebase.json` and this guide. Do not work inside Style. Use the same directory in each terminal.

### Windows PowerShell

If a working environment already exists, skip its creation. These commands put the environment first on the current terminal path without changing script execution policy.

```powershell
py -3.12 -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python --version
python -m pip install -r requirements-dev.txt
npm.cmd install -g firebase-tools@15.37.0
firebase.cmd --version
java -version
```

On the original Windows workstation the global Java shortcut points to a missing runtime. Use the existing environment and JDK in each new shell. The local cache contains the verified Firestore archive. Use that setting only when this file exists.

```powershell
$env:Path = "$PWD\.venv\Scripts;C:\Program Files\Java\jdk-25\bin;$env:Path"
if (Test-Path .local/cloud-firestore-emulator-v1.22.0.jar) { $env:FIREBASE_EMULATORS_PATH = "$PWD\.local" }
java -version
python --version
```

The original virtual environment was created by uv. To reproduce that installation when `py` cannot locate 3.12 or pip is unavailable, use the following commands with [uv](https://docs.astral.sh/uv/).

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
```

### Linux or macOS

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm install -g firebase-tools@15.37.0
java -version
firebase --version
```

Repeat the activation command in new terminals. Both operating system paths should resolve the application interpreter to Python 3.12. The Unix instructions have not been executed on this Windows machine.

## 2. Set the environment and generate experiments

Local defaults work without a file. To customize, copy the example once using `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` on Unix. Leave `MEDOTIX_MODE=emulator`. Leave cloud values empty. Never place credentials under static files. Keep the demo isolated on loopback because emulator tokens are intended only for testing.

Use the following commands on either platform.

```sh
python -m medotix.forecast --seed 26
python -m medotix.simulation
python scripts/check_language_mix.py
python -m pytest -q
```

Expect 11284 rows in `data/history.csv`, 31 series in `medotix/forecast.json`, and paired results under `docs/results`. The [geography notes](docs/Design.md) explain road data, attribution and the optional rebuild. The model and results ship with the application so regeneration is optional. The integration test skips unless explicitly enabled. The browser modules ship under `medotix/static/vendor`. To restore missing copies, run `python scripts/sdk.py`. This downloads the two Firebase 12.6.0 modules and redirects the Auth module import to the local copy.

## 3. Start Firebase locally

Use [Firebase Emulator Suite](https://firebase.google.com/docs/emulator-suite) in terminal one. No Firebase login is required for this reserved demo identifier.

Windows PowerShell

```powershell
firebase.cmd emulators:start --only auth,firestore --project demo-medotix
```

Linux or macOS

```sh
firebase emulators:start --only auth,firestore --project demo-medotix
```

Wait for both services to report ready. Auth listens on 127.0.0.1 port 9099. Firestore uses 8185 because 8080 was occupied here. The emulator UI is disabled. The CLI may also use 4400 and 9150. See the [Auth connection guide](https://firebase.google.com/docs/emulator-suite/connect_auth) and [Firestore connection guide](https://firebase.google.com/docs/emulator-suite/connect_firestore).

If the first download times out, retry on a stable connection. For CLI 15.37.0 only, this machine also supports the following cache repair. Check the size and SHA256 against the installed CLI metadata before starting Java.

```powershell
New-Item -ItemType Directory -Force .local
$env:FIREBASE_EMULATORS_PATH = "$PWD\.local"
curl.exe -fL --retry 6 -C - -o .local/cloud-firestore-emulator-v1.22.0.jar https://storage.googleapis.com/firebase-preview-drop/emulator/cloud-firestore-emulator-v1.22.0.jar
Get-FileHash .local/cloud-firestore-emulator-v1.22.0.jar
```

The verified SHA256 was `9b6498b7f62714d67f48f59b3818883cd682dbcd46b9f59511de81c97bb5166c`. Discard mismatched downloads. Other CLI releases may require different files.

## 4. Seed and start the site

In terminal two, activate the Python environment and run these commands on either platform.

```sh
python -m scripts.seed_demo
python -m uvicorn medotix.main:app --host 127.0.0.1 --port 8076 --workers 1 --no-access-log
```

Seed only once per clean emulator session. Expect a synthetic week beginning two UTC dates ahead, eight waiting requests and twenty random passwords in `.local/accounts.json`. Keep this file private. Open [health](http://127.0.0.1:8076/health) and confirm emulator mode. Visit [the site](http://127.0.0.1:8076). An unsigned visit to [the workspace](http://127.0.0.1:8076/workspace) must return 401.

Use separate browser sessions or sign out between accounts. The web SDK keeps the session in the current tab. Refresh after other users take action.

| Login key | Access |
| --- | --- |
| tower | Network planning, scenario runs and exports |
| atlas | Bellevue, origin hospital for MR001 |
| bay | Elmhurst, receiving hospital for MR001 |
| cedar | Metropolitan, imaging only |
| woodhull | Woodhull Medical Center |
| harlem | Harlem Hospital Center |
| kings | Kings County Hospital Center |
| brooklyn | Brooklyn Hospital Center |
| flushing | Flushing Hospital Medical Center |
| jacobi | Jacobi Medical Center |
| lincoln | Lincoln Medical Center |
| northbronx | North Central Bronx Hospital |
| queens | Queens Hospital Center |
| southbrooklyn | South Brooklyn Health |
| staten | Staten Island University Hospital North |
| lenox | Lenox Hill Hospital |
| foresthills | Long Island Jewish Forest Hills |
| depot | Queens Supply Depot, imaging kits |
| blood | Brooklyn Blood Hub, abstract blood packs |
| patient | MR001 and personal requests |

For a live demonstration, follow the [classroom walkthrough](docs/Demo.md). Password reset links appear in the Auth emulator console. Do not share emulator logs or session links. Judge access should use supervised local sessions and fresh passwords.

## 5. Run integration checks

Only run reset against this disposable emulator project. It erases its entire local Auth directory and Firestore database, including any new test users. The reset command refuses hosted mode. Leave the site and emulators running and use a third activated shell. Tests change the demonstration data.

Windows PowerShell

```powershell
python -m scripts.seed_demo --reset
$env:TEST_EMULATORS='1'
python -m pytest -q
Remove-Item Env:TEST_EMULATORS
python -m scripts.seed_demo --reset
python tests/story.py
python tests/map_browser.py
python tests/supply_browser.py
python tests/auth_browser.py
python tests/browser.py
python -m scripts.seed_demo --reset
```

Linux or macOS

```sh
python -m scripts.seed_demo --reset
TEST_EMULATORS=1 python -m pytest -q
python -m scripts.seed_demo --reset
python tests/story.py
python tests/map_browser.py
python tests/supply_browser.py
python tests/auth_browser.py
python tests/browser.py
python -m scripts.seed_demo --reset
```

The story expects a fresh seed. The layout script uses installed Chrome and rewrites the three documentation screenshots. Close any old signed sessions after a reset. Verify lint and types with `ruff check medotix tests scripts`, `ruff format --check medotix tests scripts` and `python -m mypy medotix`. Review [validation](IMPLEMENTATION_REPORT.md).

## 6. Optional Firebase Spark setup

Only proceed with permission for a dedicated synthetic project. If a step requests billing, a card, a paid feature or an upgrade, stop and continue locally. Check the [plan documentation](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans).

1. In Firebase Console create or select an isolated project. Keep Spark and verify no billing account is attached. Skip Analytics. Record its actual project ID.
2. Register a web application in project settings. Copy only `projectId`, `apiKey`, `authDomain` and `appId` into a JSON object for `FIREBASE_WEB_CONFIG`. These are public client values. Keep service account credentials separate.
3. Under Authentication, enable [email and password](https://firebase.google.com/docs/auth/web/password-auth). Check the authorized domains for your chosen host and authentication flow. Configure the reset email and verify its action URL. Restrict access to a supervised demonstration and use only synthetic identities. Disable public registration at the provider when the demonstration ends.
4. Create only the default Firestore database in Standard edition with production rules. Choose the location carefully. Review the [free quotas](https://firebase.google.com/docs/firestore/quotas). At review time the single free database allowed 50000 reads and 20000 writes per day. Check the console again before use. Do not enable backups, TTL, point in time recovery or paid extensions.
5. Review [Firestore rules](https://firebase.google.com/docs/firestore/security/get-started). This application denies all browser reads and writes. There are no custom composite queries. The index configuration exempts large board maps. On an authorized machine authenticate the CLI and apply the rules and indexes only to the intended new project. Do not overwrite another application’s rules.

```sh
firebase login
firebase deploy --only firestore:rules,firestore:indexes --project YOUR_VERIFIED_PROJECT_ID
```

Use `firebase.cmd` instead of `firebase` in PowerShell if scripts are blocked. Check the published rules in the console. The [Admin SDK](https://firebase.google.com/docs/admin/setup) bypasses these rules. The backend verifies [ID tokens](https://firebase.google.com/docs/auth/admin/verify-id-tokens), revocation and membership.

6. Create a dedicated service identity limited to the isolated project. Grant Firestore data access and Auth user lookup needed for revocation checks. Start with Cloud Datastore User and Firebase Authentication Viewer, then reduce scope if possible. Never grant project Owner. If policy prohibits service keys, stay local. Supply the service JSON through a protected environment secret. Never paste it in commands, source, screenshots or browser settings.
7. Manually create twenty synthetic accounts in Firebase Authentication using unique private passwords. Verify their UIDs independently. For a single seed process set `DEMO_UIDS` to a JSON object mapping each of the twenty keys in the table to the matching real UID. Use the same environment settings as the hosted app below. Run `python -m scripts.seed_demo --hosted` once from a secure terminal. It only binds existing identities and refuses an existing calendar. Remove `DEMO_UIDS` afterward. Never put the UID map in public assets. Ordinary new accounts receive patient access only.

## 7. Prepare GitHub and an archive

The working folder already has local Git metadata. On a new copy without it run `git init -b main`. Check permission to distribute supplied branding separately. Review every file, including screenshots and generated data, before any public release.

```sh
git status --short --untracked-files=all
git check-ignore .local/accounts.json .env
python scripts/package.py
```

The archive at `dist/medotix.zip` includes the application, small model, public benchmark, dependencies manifest, license and startup command. It excludes local accounts, original Style folder, source data and tools. Review its contents. For GitHub, create an empty repository only when authorized. Stage reviewed files explicitly, inspect `git diff --cached`, commit locally and add the verified remote. Push only with separate publication approval. Never commit credentials, logs or environments. Rotate any exposed key immediately.

## FastAPI Cloud deployment

Check [Hobby pricing](https://fastapicloud.com/pricing/) and [Firebase Spark allowances](https://firebase.google.com/pricing) first. The verified team had 180 Nano replica hours, 500 build minutes and 5 GB outbound data per billing period. Use a single Nano replica at most for a small demonstration and keep automatic sleep enabled. Monitor usage across the team. Stop if either service requests billing details or an upgrade.

1. In the FastAPI Cloud dashboard choose **Create App**, then **Deploy with CLI**. Create an empty app. Record the app ID and assigned hostname. Leave the app directory blank.
2. From the project root, use Python 3.12 and [uv](https://docs.astral.sh/uv/). The script stages the runtime in `dist/fastapi-cloud`. Its entry point requires hosted mode. The offline check uses a test credential and makes no cloud requests.

Windows PowerShell

```powershell
python scripts/package_cloud.py
uv venv --python 3.12 .local/cloud-venv
uv pip install --python .local/cloud-venv/Scripts/python.exe -r dist/fastapi-cloud/pyproject.toml
.local/cloud-venv/Scripts/python.exe -B tests/cloud_smoke.py
$cli = ".\.local\cloud-venv\Scripts\fastapi.exe"
$appId = "YOUR_APP_ID"
& $cli login
& $cli cloud link --app-id $appId --path dist/fastapi-cloud
& $cli cloud apps get $appId
```

Linux or macOS

```sh
python3 scripts/package_cloud.py
uv venv --python 3.12 .local/cloud-venv
uv pip install --python .local/cloud-venv/bin/python -r dist/fastapi-cloud/pyproject.toml
.local/cloud-venv/bin/python -B tests/cloud_smoke.py
cli=.local/cloud-venv/bin/fastapi
appId=YOUR_APP_ID
"$cli" login
"$cli" cloud link --app-id "$appId" --path dist/fastapi-cloud
"$cli" cloud apps get "$appId"
```

3. Check the reported app, team and URL before saving anything. Use the [environment settings](https://fastapicloud.com/docs/builds-and-deployments/environment-variables/) for this app. Save the following five settings before the first build. Use the **Secret** switch when creating the service account variable. Keep its JSON outside the project and preserve the escaped newlines inside the private key.

| Name | Value |
| --- | --- |
| MEDOTIX_MODE | `hosted` |
| PUBLIC_HOST | Assigned hostname only, without scheme, port or path |
| FIREBASE_PROJECT_ID | Project ID from section 6 |
| FIREBASE_WEB_CONFIG | JSON object with the four public fields from section 6 |
| FIREBASE_SERVICE_ACCOUNT | Encrypted secret containing the complete service account JSON |

4. Confirm the offline check passed and the service credential is marked secret. Use only the staged folder for deployment. In PowerShell run `& $cli deploy .\dist\fastapi-cloud --app-id $appId`. In a Unix shell run `"$cli" deploy dist/fastapi-cloud --app-id "$appId"`. Wait for the build and verify the assigned HTTPS URL and `/health`.
5. For updates, rerun the packaging script, the offline check and the deploy command. The local app link survives repackaging. Keep private credentials, logs and test accounts outside the release directory. The GitHub repository is independent of the hosted deployment.

## 8. Manual Azure eligibility and cost gate

Read [Azure for Students](https://azure.microsoft.com/en-us/free/students), [spending limits](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/spending-limit) and [Linux App Service pricing](https://azure.microsoft.com/en-us/pricing/details/app-service/linux/). Our subscription offered F1 in the creation form but showed zero quota in all 51 listed regions. We stopped at the upgrade prompt.

1. Confirm a valid eligible subscription with no payment details required and spending protection active. Keep the spending limit enabled. Do not use student credits to pay for infrastructure.
2. Before creating anything, check Linux App Service **Free F1** in the exact subscription and region. Confirm a zero price before discounts or credits and no other billable resources. F1 has tight shared CPU and memory limits. Pricing lists 60 CPU minutes daily and 1 GB memory. Verify current portal values.
3. Stop if the SKU is absent, the review screen is ambiguous, payment information is requested, protection is unavailable or any other component incurs cost. Avoid automatic templates and quick create commands that select paid plans.
4. Only after authorization, select Web App, Code, Linux, one Free F1 plan and a supported native Python 3.12 runtime. Disable optional paid monitoring, storage and integrations. Leave scale out, deployment slots, registries and paid certificates unused. Require HTTPS only and use the default hostname. Check the final resource list and cost again before confirming.

## 9. Configure and deploy the source

Consult [Python App Service](https://learn.microsoft.com/azure/app-service/quickstart-python), [custom startup](https://learn.microsoft.com/en-us/azure/developer/python/configure-python-web-app-on-app-service) and [ZIP deployment](https://learn.microsoft.com/en-us/azure/app-service/deploy-zip). Use the portal’s application settings. Restart after updates.

| App setting | Value |
| --- | --- |
| MEDOTIX_MODE | hosted |
| PUBLIC_HOST | Exact Azure hostname without scheme or path |
| FIREBASE_PROJECT_ID | Actual Spark project ID |
| FIREBASE_WEB_CONFIG | Public JSON from step 6 |
| FIREBASE_SERVICE_ACCOUNT | Protected single JSON string with escaped newlines preserved |
| SCM_DO_BUILD_DURING_DEPLOYMENT | true |
| OPENBLAS_NUM_THREADS | 1 |
| OMP_NUM_THREADS | 1 |

Remove any emulator host variables. Restrict portal access to the secret. Avoid diagnostic dumps. Set Startup Command to `sh startup.sh`. The script runs the following from the source root.

```sh
python -m uvicorn medotix.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log
```

The cloud port must be verified against the selected runtime. Local Windows testing used port 8076. Use Azure CLI only for an existing verified F1 app. The following commands work in PowerShell and Unix shells after replacing the placeholders.

```sh
az login
az account show
az appservice plan show --resource-group YOUR_GROUP --name YOUR_PLAN --query sku
az webapp deploy --resource-group YOUR_GROUP --name YOUR_APP --src-path dist/medotix.zip --type zip
```

Stop before deployment unless the plan shows F1 and the correct subscription. Check the build log for dependency installation. If native wheels, memory or CPU quotas prevent launch, revert to local execution. Do not upgrade. All functional pages must remain on this one origin.

## 10. Verify, monitor and clean up

1. Open the actual HTTPS address and `/health`. Expect hosted mode. Confirm HTTP redirects to HTTPS, unauthenticated `/workspace` returns 401 and no secret appears in public HTML or configuration.
2. Sign in with the synthetic users and confirm the dashboards, role restrictions and unchanged board revision. Exercise password resets, approvals, shipments and other changes in the isolated emulators. Keep credentials and tokens out of recordings.
3. Watch the hosting provider's usage page and Firebase Usage. Stop hosted activity on any unexpected charge, quota exhaustion or change to eligibility. If the app sleeps, start it manually before recording. Avoid automated polling.
4. For changes, rerun tests, rebuild the provider specific package and repeat the cost checks. Keep the previous release for rollback. Recheck schema compatibility first.
5. [Firebase Hosting](https://firebase.google.com/docs/hosting) is optional. This build serves its landing page from FastAPI. If separately authorized, a static Spark page may link directly to the verified HTTPS address. Never configure a compute rewrite. Do not upload the project root.
6. After a hosted demonstration, disable access, revoke service keys and remove only the dedicated demo resources after owner confirmation. Check the subscription and cost dashboard again. Locally, stop both terminals with Ctrl+C. Emulator state is temporary. Reset or seed again for a new session.

If a session expires, sign in again. For stale actions refresh the workspace before retrying. If dates have passed, reset the isolated local demo. For missing services verify both emulator ports, Java and the working directory. For authentication failures check the exact web project, authorized domain, UID map and service account permissions. Never switch to a fake database to conceal an error.
