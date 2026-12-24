# MedotiX · New York care network

An earlier appointment is only useful if the receiving hospital has the time and supplies to deliver it. MedotiX coordinates scheduled visits, facility capacity and medical supplies in one fictional healthcare network.

**GenHacks 2026 · Healthcare & Environmental**  
Academic Python project for the Master’s programme in Data & AI at INPT.

**[Open the live demo](https://medotix.fastapicloud.dev)** · [Service health](https://medotix.fastapicloud.dev/health)

The demo runs on FastAPI Cloud Hobby with Firebase Spark. The first request may take longer after inactivity. Use only fictional data. Staff access is supervised. To explore every role with your own temporary accounts, follow the local instructions below.

[Setup and deployment](Deployement.md) · [Python report](PYTHON_MODULE_REPORT.md) · [Demo script](HACKATHON_SUBMISSION.md) · [Verification](IMPLEMENTATION_REPORT.md)

![MedotiX with its local fallback map](docs/landing.png)

The live map uses Leaflet and OpenStreetMap. The screenshot shows the fallback layer tested without external tiles.

## Explore the map and request supplies

Search 16 New York hospitals across all five boroughs and follow 31 simulated links to two supply hubs. Select Woodhull, then the Queens Supply Depot. Hospital staff can request imaging kits directly, track approval and confirm receipt. Approved orders and appointments draw from the same inventory.

[Classroom walkthrough](docs/Demo.md) · [Geography and attribution](docs/Design.md)

The hospitals and locations are real. The hubs, routes, staffing, service availability and records are fictional. No hospital affiliation is implied.

## One request, three decisions

Bellevue expects more imaging visits than it can handle. Elmhurst has space. Each visit requires two fictional kits held at Queens Supply Depot. Can the network offer a visit without overcommitting either the room or the depot?

* **Patients** choose a service, date range, area, travel limit and access needs. They can request a different time, decline or accept an offer and see which approvals remain.
* **Hospitals** review eligibility and staff priority, manage windows, evaluate referrals and record receipt and completion.
* **Distributors** inspect stock, protected reserves and expiry. They approve or reject a proposed allocation and can record simulated dispatch after confirmation.
* **Control Tower** forecasts demand and finds feasible assignments. Each proposal shows the inputs, alternatives and a comparison with local scheduling. The administrator can also run a separate network simulation and export the results.

The final approval triggers a Firestore transaction. A stale decision cannot overwrite a newer booking. An approval never sends a physical order.

## What the experiment found

The original three hospital benchmark uses five simulated days and seed 26. Both strategies saw the same synthetic requests and withdrawals.

| Measure | Local scheduling | MedotiX |
| --- | ---: | ---: |
| Visits served out of 69 | 43 | 64 |
| Requests left open | 26 | 5 |
| Mean wait score in days | 2.159 | 1.130 |
| Capacity used | 35.83% | 53.33% |
| Unmet supply units | 50 | 8 |
| Expired units | 12 | 12 |
| Transport proxy in km | 347.75 | 476.39 |

The extra visits required more simulated transport. Expiry did not improve. Open requests count through the day after the experiment ends. With both suppliers blocked, both approaches left all 134 requests unresolved. These experiments measure model behaviour and give no evidence of clinical outcomes or emissions savings.

[Raw results](docs/results/standard.json) · [Second seed](docs/results/repeat.csv) · [Disruption](docs/results/stress.json)

## Inside the application

Python handles authorization, state changes, forecasting, optimization, simulation and rendering. FastAPI serves Jinja pages and protected fragments from one origin. The modular Firebase SDK handles authentication. The server verifies tokens, checks memberships and owns all Firestore access.

Pandas and NumPy prepare 31 daily series. Scikit learn Ridge competes with a weekly baseline on chronological data. SciPy solves a sparse binary allocation problem. An event simulator compares the plan with priority ordered local queues. The engine also runs without a browser.

![Control Tower](docs/tower.png)

## Run locally

Use Python 3.12, Node.js, Firebase CLI and Java 21 or newer. Start the isolated emulators in one terminal from the project root.

```sh
firebase emulators:start --only auth,firestore --project demo-medotix
```

In another terminal with a Python environment active, run the following commands. The small model and browser modules are included.

```sh
python -m pip install -r requirements-dev.txt
python -m scripts.seed_demo
python -m uvicorn medotix.main:app --host 127.0.0.1 --port 8076 --workers 1 --no-access-log
```

Open [MedotiX locally](http://127.0.0.1:8076). Find generated credentials in `.local/accounts.json`. Sign in as `tower`, run allocation and follow request `MR001` with `bay`, `depot` and `patient` in separate browser sessions. See the [Windows instructions](Deployement.md) for the installed JDK and local emulator cache.

## Scope and opportunity

Proposed customers include healthcare networks, facilities and authorized suppliers. Subscriptions and optional integration services could support free patient access. Regional institutions could use scenario comparisons for capacity planning. These are hypotheses awaiting customer research.

The prototype covers a single small fictional network, two services and a weekly schedule. It assumes abstract resources, direct routes and a fixed lead time. It cannot diagnose, dispatch emergency services, decide blood compatibility or authorize real care. Real use would require independent clinical, operational, privacy and security review.

[Landing screen](docs/landing.png) · [Patient view](docs/patient.png) · [Design notes](docs/Design.md)

## Credits and rights

Original application code is offered under [Apache License 2.0](LICENSE). The supplied MedotiX identity, imagery and icons remain subject to their owners’ rights. The supplied font licenses are included in [brand](medotix/static/brand). The Firebase browser modules are distributed under the [Firebase JavaScript SDK license](https://github.com/firebase/firebase-js-sdk/blob/main/LICENSE). Dependencies retain their respective licenses. Development used AI assistance.
