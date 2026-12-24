<p align="center">
  <a href="https://medotix.fastapicloud.dev"><img src="medotix/static/brand/MedotiX-Signature.svg" width="265" alt="MedotiX"></a>
</p>

<h1 align="center">Hospital scheduling and supply coordination in New York City</h1>

<p align="center">
  <a href="https://medotix.fastapicloud.dev"><strong>Explore the live map</strong></a> ·
  <a href="docs/Demo.md">Classroom walkthrough</a> ·
  <a href="Deployement.md">Setup guide</a> ·
  <a href="PYTHON_MODULE_REPORT.md">Python report</a>
</p>

An imaging appointment needs an open time slot and two kits. What happens if one hospital has a waiting list, another has an opening, and both depend on the same depot?

**MedotiX** is a Python simulation that checks the appointment, travel distance and available stock together. Explore **16 hospitals across all five boroughs**, compare routes and follow a supply request from approval to receipt.

> Hospital locations and the two listed health systems are real. The supply hubs, referrals, staffing, inventory and patient records are simulated. Use fictional data only. MedotiX has no hospital affiliation and cannot book care or send real supplies.

## Try the map without signing in

1. [Open MedotiX](https://medotix.fastapicloud.dev) and search for **Woodhull**.
2. Choose **From Supply depot** to trace the **4.63 km** route from Queens.
3. Close the route. Under **Road distance to another hospital**, select **Staten Island** to see the **21.37 km** route.
4. Zoom out beyond New York. The map stays visible outside the hospital network. Use the square control to return to all facilities.

![MedotiX directory and supply routes with the local fallback map enabled](docs/landing.png)

The live map uses Leaflet and OpenStreetMap. This screenshot shows the local fallback when street tiles are unavailable. **All systems** lets you filter by NYC Health + Hospitals or Northwell Health.

Python computes 240 directed hospital routes from [NYC Street Centerline](https://data.cityofnewyork.us/d/inkn-q76z) data. Distances follow roads between nearby junctions and account for travel direction. They exclude live traffic, driveway access and turn restrictions. [Map sources and routing method](docs/Design.md)

## Two workflows, one inventory

| Workspace | What you can do |
| --- | --- |
| Patient | Request imaging or day care, set a travel limit, compare offers and accept or reschedule. |
| Hospital | Review eligibility, adjust appointment capacity, request supplies and confirm deliveries. |
| Supplier | Check reserves and expiry, review requests, approve quantities and dispatch stock. |
| Control Tower | Forecast demand, allocate appointments, inspect alternatives and run disruption scenarios. |

**Appointments.** The receiving hospital, supplier and patient must agree. The final decision triggers a Firestore transaction that checks the latest capacity and stock before reserving both.

**Direct supply orders.** A hospital can order independently of an appointment. Approval reserves units, dispatch deducts them and the hospital confirms receipt. The same stock ledger prevents a second request from taking reserved units.

![Control Tower showing demand, available capacity and waiting requests](docs/tower.png)

[Patient view](docs/patient.png) · [Demonstrate both workflows](docs/Demo.md) · [Verification report](IMPLEMENTATION_REPORT.md)

## What did coordination change?

In a separate **three hospital benchmark**, coordination served **21 more visits** over five simulated days. Both strategies received the same 69 requests after withdrawals, using seed 26.

| Measure | Local scheduling | MedotiX |
| --- | ---: | ---: |
| Visits served | 43 | 64 |
| Requests left open | 26 | 5 |
| Mean wait score in days | 2.159 | 1.130 |
| Unmet supply units | 50 | 8 |
| Expired units | 12 | 12 |
| Simulated freight distance in km | 347.75 | 476.39 |

Serving more visits increased transport distance. Expiry stayed the same. The wait score counts unresolved requests through the day after the experiment ends. These results describe the synthetic benchmark and cannot establish clinical outcomes or emissions savings.

[Benchmark data](docs/results/standard.json) · [Second seed](docs/results/repeat.csv) · [Supply disruption](docs/results/stress.json)

## How it works

* **Forecasting.** NumPy and pandas prepare 31 daily demand series. Python compares Ridge regression with a weekly baseline using chronological validation.
* **Allocation.** SciPy solves a constrained assignment problem using eligible hospitals, time windows, travel limits, stock, expiry and delivery lead time.
* **Application.** FastAPI and Jinja serve the interface. Firebase Authentication identifies each user. Python checks permissions and commits changes, audit events and notifications to Firestore.
* **Hosting.** The demonstration runs on FastAPI Cloud Hobby and Firebase Spark within free quotas. The first request after inactivity can take longer. Road calculations use bundled data and require no paid routing API.

## Run locally

Use Python 3.12, Node.js, the Firebase CLI and Java 21 or newer. From the repository root, start the local Authentication and Firestore emulators in one terminal.

```sh
firebase emulators:start --only auth,firestore --project demo-medotix
```

In a second terminal, activate your Python environment and run the following commands once the emulators are ready.

```sh
python -m pip install -r requirements-dev.txt
python -m scripts.seed_demo
python -m uvicorn medotix.main:app --host 127.0.0.1 --port 8076 --workers 1 --no-access-log
```

Open [the local app](http://127.0.0.1:8076). The seed creates 20 temporary accounts and saves their passwords privately in `.local/accounts.json`. Run it once per fresh emulator session. Try `woodhull` and `depot` in separate sessions for a supply order, or start with `tower` to allocate appointments.

Run `python -m pytest -q` for the default tests. The [setup guide](Deployement.md) covers Windows, emulator integration tests and deployment. Keep credentials and service account files out of Git.

## Project context

MedotiX is an academic project for the Master’s programme in Data & AI at INPT and the [GenHacks 2026 Healthcare & Environmental track](HACKATHON_SUBMISSION.md).

Hospital networks and suppliers could use a planning tool like this to compare staffing and delivery scenarios. Institutional subscriptions and integration services could fund free patient access. This business model remains unvalidated. The prototype assumes a weekly schedule and one lot per resource. Real deployment would require clinical, operational, security and privacy review.

## License and credits

Original code uses the [Apache License 2.0](LICENSE). The MedotiX identity remains subject to its owners’ rights. See the [Inter font license](medotix/static/brand/inter-OFL.txt), [Leaflet license](medotix/static/vendor/leaflet-LICENSE.txt), [Firebase SDK license](https://github.com/firebase/firebase-js-sdk/blob/main/LICENSE) and [OpenStreetMap attribution](https://www.openstreetmap.org/copyright). Development used AI assistance.
