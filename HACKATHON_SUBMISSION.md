# MedotiX

**The right care. The right resources. The right time.**

GenHacks 2026 · Healthcare & Environmental

## The opportunity

A patient could travel to another hospital for an earlier appointment. That hospital has a free window. The required supplies are still at a depot. Which team can see the whole problem before anyone makes a promise?

This coordination gap inspired MedotiX. Patients can compare practical alternatives, hospitals can review capacity and suppliers can see where stock is needed. Our proposed business model pairs free patient access with subscriptions for networks and distributors. Regional planning and integration services are possible extensions. Customer demand remains untested.

## What works

The map connects eight real New York hospital locations to two simulated suppliers. A hospital can request stock independently of an appointment. The supplier reviews available units above reserve, approves and dispatches the order. The receiving hospital confirms delivery.

Patients request scheduled services within their travel and access limits. Staff authorize eligibility and priority. The Control Tower compares demand with open windows and searches for an assignment with an eligible supply route. Hospital, supplier and patient must all agree. A transaction checks the latest state before it holds a place and reserves units.

The distinctive feature is a shared decision across these layers. An empty room without supply cannot become a valid proposal. The separate scenario editor lets judges change volume, outages, supply access and horizon without affecting the appointment ledger.

FastAPI, Jinja, Firebase Auth and Firestore connect the four workspaces. Python prepares synthetic observations with Pandas and NumPy, compares Ridge with a seasonal forecast, solves a constrained assignment problem using SciPy and replays event streams. The browser handles sign in and interactions. The [academic report](PYTHON_MODULE_REPORT.md) explains the models.

## Evidence and limitations

The synthetic history contains 364 days per series. On 56 held out Bellevue imaging days, Ridge recorded 2.050 mean absolute error compared with 3.768 for the weekly baseline. A fictional campaign flag is known in advance. The model cannot foresee unexpected disasters.

In a five day experiment with seed 26, 69 requests remained after withdrawals. The local strategy served 43 and coordination served 64. Mean wait scores were 2.159 and 1.130 days including a penalty for open requests. Simulated freight rose from 347.75 to 476.39 km. Both lost 12 units to expiry. The second seed served 41 and 66 out of 77. Blocking both suppliers left all 134 stress requests open. [Download the comparison](docs/results/standard.csv).

The challenging part was keeping tentative offers separate from commitments during concurrent review. We used version checks, an atomic ledger and retry receipts. Fixed supply rules and straight line distances simplify an operational setting considerably. All records are fictional. The prototype provides no diagnosis, clinical urgency assessment, transfusion decision, emergency direction or authority to dispatch. Independent security, logistics, privacy and clinical validation would be essential. No environmental or clinical benefit has been established.

## Judge walkthrough

Follow [local setup](Deployement.md) and use the private logins generated on that machine. Before recording, reset the disposable project and prepare separate browser sessions for tower, bay, depot and patient. The seed already contains approved requests at Bellevue. To show intake as well, create a separate day care request in patient and review it in atlas. Refresh after switching users. The recording should exclude credentials, email fields, logs and browser developer tools containing tokens.

## Elevator pitch

When a patient needs an appointment, the nearest hospital can be full while a second has time but lacks supplies. MedotiX checks those constraints together. It shows staff why a proposed visit fits, gives the patient a choice and protects the final booking against conflicting reservations. A simulator lets the same teams test disruptions before changing the plan.

## Video script

For the interactive demonstration, use the [map and supply ordering walkthrough](docs/Demo.md). The recording below uses a fresh emulator session.

### 0:00 to 0:25 · The problem

Select Bellevue on the map. Follow its link to the Queens Supply Depot, then show the waiting requests.

“Bellevue has a queue. Elmhurst has free appointments. The kits are at Queens Supply Depot. How do we offer an earlier visit without promising a place or a supply that someone else needs? MedotiX brings the patient, hospital and supplier into one decision.”

### 0:25 to 1:20 · The plan

Open Control Tower, show the forecast and route diagram, then run allocation. Filter by MR001.

“These are real New York locations with simulated services and routes. A scheduled referral campaign increases expected imaging demand at Bellevue. The dotted forecast and shaded error band show the planning risk. The queue below contains actual demo requests approved by staff.

Python checks each visit against eligible hospitals, access needs, appointment windows and travel limits. It also checks reserve stock, expiry and time for delivery. Now I run the allocation. Look at MR001. The offer uses a morning window at Elmhurst and two kits from Queens Supply Depot. We can inspect the source snapshot, alternatives and the projected effect on remaining capacity. Nothing has been reserved yet.”

### 1:20 to 2:10 · The decision

In bay and depot refresh and filter for MR001. Approve in both. Refresh patient, accept, then refresh depot.

“The receiving hospital reviews the appointment. The supplier reviews the route and the two units. Each can reject the proposal. Here the patient sees a morning appointment and the travel distance, without seeing the depot inventory.

The patient accepts. The server checks all three decisions and reads the latest ledger. A single transaction confirms the appointment and reserves the kits. The distributor can now see the hold. This is a synthetic reservation. No shipment has been made.”

### 2:10 to 2:45 · The experiment

Run the default simulation and download JSON. Repeat with both suppliers blocked.

“In the separate three hospital benchmark we replayed the same arrivals and cancellations under two scheduling strategies. With seed 26 the local queue served 43 of 69 requests. Coordination served 64. The tradeoff was more transport, while expiry stayed the same. We count open requests in the wait score. Now I block both suppliers. The optimizer reports no feasible routes. These results come from Python experiments that you can repeat locally.”

### 2:45 to 3:00 · Close

“MedotiX makes a proposed visit explainable to the teams who must deliver it. Next, we would test richer logistics and validate assumptions with professionals. Today every record is fictional.”

## Submission checklist

* Team members and responsibilities: [Add names and contributions]
* Project page: [Add verified project page]
* Public repository: [MedotiX on GitHub](https://github.com/marouane-ouaomar/MedotiX)
* Live demo: [Open MedotiX](https://medotix.fastapicloud.dev)
* Embeddable YouTube or Vimeo recording: [Add public video URL after checking duration]
* Track: Healthcare & Environmental
* Original code license: Apache License 2.0. Review brand permissions before publication.
* Follow [repository preparation](Deployement.md) and verify the public links in a signed out window.
* The supplied brief lists 26 December 2026 at 22:00 GMT. Verify the deadline and requirements on the official competition page before submitting. The participant handles submission.
* Future work covers multiple lots per supplier, carrier schedules, scenario calibration, independent accessibility review and supervised partner studies.

The live demo and source are public. The team must still complete the submission details and recording.
