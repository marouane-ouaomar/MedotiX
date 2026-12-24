# MedotiX implementation and verification

## Delivery status

The [live application](https://medotix.fastapicloud.dev) runs on FastAPI Cloud Hobby with Firebase Authentication and Cloud Firestore on Spark. The [source repository](https://github.com/marouane-ouaomar/MedotiX) includes [design notes](docs/Design.md) and the assets used by the application. The original Style folder, credentials and local deployment settings stay outside Git.

The Azure for Students subscription showed zero F1 quota across all listed regions. The team kept the free plans and deployed on FastAPI Cloud instead. See the [deployment guide](Deployement.md) for the cost checks and packaging steps.

## Start here

When the local processes are running, open [the site](http://127.0.0.1:8076) and use the generated private file `.local/accounts.json`. Start with tower and run allocation. Open MR001 in bay and depot and approve both proposals. Sign in as patient and accept the offer. Refresh the other sessions. The expected commitment is one morning visit at Elmhurst and two imaging kits. Record dispatch from depot, then receipt and completion from bay. These are demonstrations with fictional stock.

For a restart on the original workstation use two PowerShell terminals in the project root. The local emulator archive and JDK are already present.

```powershell
$env:Path = "C:\Program Files\Java\jdk-25\bin;$env:Path"
$env:FIREBASE_EMULATORS_PATH = "$PWD\.local"
firebase.cmd emulators:start --only auth,firestore --project demo-medotix
```

After both emulator services are ready, use the second terminal. Skip seeding if this emulator session already has a calendar.

```powershell
.venv\Scripts\python.exe -m scripts.seed_demo
.venv\Scripts\python.exe -m uvicorn medotix.main:app --host 127.0.0.1 --port 8076 --workers 1 --no-access-log
```

After the calendar passes, use `python -m scripts.seed_demo --reset` with the project interpreter only for a disposable local session. This clears all accounts and records in the dedicated emulators and generates new credentials. The local ports differ from cloud defaults because Windows blocked port 8000 and port 8080 was occupied.

## Functionality

* Authentication uses the bundled Firebase web modules and server verification. New users have patient scope. The seed creates trusted memberships for the 16 hospitals, two suppliers, the patient and administrator.
* The request form records service, date window, region, distance and step free preference. Staff approve eligibility and set priority. Patients see a limited view of alternatives and can decline, cancel or replace requests.
* The Control Tower shows forecast pressure, a New York map, proposed movements, assignment evidence, a local scheduling comparison, recent events and a separate configurable simulation.
* Each supplier sees its own stock, safety floor, reservations, route coverage, expiry and pending resource proposals. Each hospital sees relevant requests, capacity controls, approved requirements and shared supplier summaries. Appointments generate supply proposals. Hospitals can also request supplies directly. Approval holds stock, dispatch debits it and the hospital acknowledges receipt. See the [classroom demo](docs/Demo.md).
* All three parties must agree before the server records an appointment and stock hold. Dispatch debits held units. Receipt and completion are separate staff actions. Cancellation releases commitments before dispatch. A version change returns a conflict. Audit receipts and scoped notifications commit with the board.
* The administrator can download the last experiment as CSV or JSON. The three local benchmark pairs are also recorded under [docs/results](docs/results).

## Checks performed

| Check | Observed result |
| --- | --- |
| Python 3.12.14 dependencies | Installed in the project environment, imported and exercised |
| Pytest | 26 unit tests and one separate emulator integration test passed |
| Ruff check and format verification | Passed across 34 Python files |
| mypy with check untyped defs | Passed across 15 application modules |
| Firebase CLI 15.37.0 and JDK 25 | Local Auth on 9099 and Firestore on 8185 |
| Real emulator workflow | Registration, role isolation, staff review, transaction, audit, shipment and completion passed |
| Contention | Concurrent accept calls produced one success and one conflict, with one reservation |
| Browser test tests/map_browser.py | Desktop and phone zoom, world boundaries with tiles blocked, system filters and directed road previews passed |
| Browser test tests/story.py | New request, eligibility, allocation, three approvals, inventory, standard and disrupted runs, JSON download and sign out passed |
| Browser test tests/auth_browser.py | Mobile keyboard registration, sign out and Auth emulator password reset queue passed |
| Browser test tests/supply_browser.py | Woodhull selected the Queens depot on the map and requested three kits. Approval, dispatch, receipt and isolation from unrelated staff passed. |
| Browser test tests/browser.py | All four overviews fit widths 390, 820, 1366 and 1920 without document overflow |
| Source archive | 59 entries, ZIP integrity checked, extracted application, static script, model and unauthorized access smoke passed |
| Docker | Desktop Linux engine unavailable, no container image tested or supplied |
| Hosted deployment | The health endpoint reported hosted mode. The public page and bundled browser files matched the prepared release. Anonymous workspace access returned HTTP 401. |
| Hosted access checks | All twenty synthetic logins opened and refreshed the correct workspace. The administrator could open the simulation. Each other account received HTTP 403 for that view. Both suppliers were denied the capacity view. The patient saw MR001 without MR002 and received HTTP 403 for inventory. |

The hosted checks blocked application commands. The supply browser test exercised a direct order at Woodhull and verified isolation from other hospitals and suppliers. The tests exercised reads and sign ins. Reservation and shipment changes were tested separately on the local emulators.

The emulator checks rejected malformed bearer tokens, direct Firestore reads and writes, patient access to other accounts, forged role fields and unauthorized staff decisions. The test client issued one Starlette deprecation warning about its HTTP transport. The current tests passed. The browser password test checked the emulator queue, without sending real email. No independent accessibility certification, penetration test, live token expiry test or hosted load test was performed.

## Evidence

| Scenario | Local | Coordinated |
| --- | ---: | ---: |
| Seed 26, visits out of 69 | 43 | 64 |
| Seed 41, visits out of 77 | 41 | 66 |
| No supply, visits out of 134 | 0 | 0 |
| Standard simulated distance in km | 347.75 | 476.39 |
| Standard expired units | 12 | 12 |

The New York map includes 16 hospitals and 31 supply connections. The original three hospital benchmark uses 13 km for both policies. The operational New York map uses a 40 km limit. Bellevue imaging daily MAE was 2.050 for Ridge and 3.768 for the weekly baseline. [Evaluation and assumptions](PYTHON_MODULE_REPORT.md) explain the chronological split, logistics, fairness diagnostics and limitations.

## Source composition

`python scripts/check_language_mix.py` counted 112458 Python bytes, 14178 HTML and Jinja bytes, 16957 CSS bytes, 15807 JavaScript bytes and 289 SVG bytes in the application. The result was **70.42% Python** out of 159689 bytes. Tests and scripts are measured separately. Original brand material, vendor SDK, generated artifacts, metadata, startup infrastructure, data, caches, dependencies and documents are excluded. GitHub Linguist applies its own file selection.

The prose audit retained required syntax in commands, links, attributes, file paths, official dependency names, identifiers, dates, numeric values and Markdown tables. Original license and vendor texts are preserved.

## Limits and remaining work

The weekly Firestore board supports up to 120 direct orders and 60 appointment records, with five active requests per patient. One board version favors consistency over concurrent write throughput. Service access and reserve quantities are fictional policy inputs. Planning does not hold tentative offers across runs, so later approvals can conflict. Users refresh to see other sessions. The prototype uses UTC date windows, a single lot per resource, aggregate forecasts and direct routes. Receiving and completing a shipment can be demonstrated immediately on the synthetic clock.

Before each demonstration, check the free plan allowances, app health and appointment dates. Planning requires at least one calendar day of lead time in UTC. An administrator can open the next seven days under Capacity. Suppliers can replace a lot nearing expiry in Inventory. These actions preserve order counts and existing appointments. Complete the team information and timed recording before submission. The [submission file](HACKATHON_SUBMISSION.md) contains the script. No regulatory compliance, medical validity or guaranteed savings are claimed.
