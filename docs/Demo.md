# Classroom demonstration

[Open MedotiX](https://medotix.fastapicloud.dev). Use separate browser sessions for each account. Sign in before sharing your screen. All staff and stock are simulated. The hospital names and locations are real.

## 1. Show the network

Select **Woodhull** on the map. Two links remain highlighted. Switch **Connections** off and back on. Select **From Supply depot** to trace the 4.63 km road estimate from Queens. No real shipments occur.

Close the route. Choose **Road distance to another hospital** and select **Staten Island** to show a 21.37 km journey from Woodhull. Zoom out beyond New York. The underlying world map stays visible. Select the square control to return to the city. Use **All systems** to isolate the hospitals in either of the two documented systems.

## 2. Request three kits

1. As `woodhull`, open **Request supplies**. You can also select **Network map**, then **Supply depot**, then **Request supplies**.
2. Choose **Queens Supply Depot**, enter **3** units and click **Send request**. Confirm and note the order number. Its state is **Pending**.
3. As `depot`, open **Supplies**. Refresh if necessary. Check the hospital and quantity, then choose **Approve**. Show the reservation in **Inventory**. The count on hand is unchanged.
4. Return to **Supplies** and choose **Dispatch** on the same order. The count on hand falls by three and the reservation clears.
5. As `woodhull`, refresh **Supplies** and select **Confirm receipt**. The order reads **Received**. Use **Closed** to find it again.
6. As `tower`, open **Notifications** to see the order history. If you need to stop before dispatch, use **Cancel request** at the hospital to release any reservation.

## 3. Coordinate an appointment

1. Check **Capacity** as `tower`. If the calendar is old, use **Extend calendar** to open seven days starting tomorrow. This keeps existing requests on their original dates. If the supplier has an expired lot, sign in as `depot` and choose **Inventory**, then **Replace demo lot**.
2. As `patient`, choose **Request an appointment**. Select **Imaging**, **Bellevue**, a future date in the calendar, **Central** and **Either**. Send and copy the new request ID. Use a fresh request for the live demo because older dates may have passed.
3. As `atlas`, search **Requests** for that ID. Click **Approve eligibility**.
4. As `tower`, click **Run allocation**. Find the ID and expand **Why this offer?** to show the selected hospital and alternatives. Check **Network map** for a referral if the destination differs from Bellevue.
5. Follow the actual destination in the offer. Sign in with the corresponding hospital key from the [account table](../Deployement.md), filter by ID and approve. As `depot`, use **Requests** for the appointment and approve it. **Supplies** is for independent stock orders.
6. As `patient`, refresh, find the ID and **Accept offer**. All three decisions are required. Show **Confirmed** and the two reserved kits in the supplier inventory.
7. As `depot`, choose **Record dispatch**. As the receiving hospital, refresh and choose **Record receipt**, then **Complete visit**.

## 4. Explain the result

As `tower`, run the default **Simulation**. Compare visits served, wait and travel. Block both suppliers and repeat. The simulation uses a separate three hospital benchmark so its results remain comparable to the original experiment. It does not consume operational stock.

Live commands persist. For a repeatable rehearsal with disposable data, follow the [local setup](../Deployement.md) and run the same steps in the emulator.
