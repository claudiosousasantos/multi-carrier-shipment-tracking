import json
import re
import pandas as pd

carrier_a_feed = '''
{"carrier": "AlphaExpress", "shipments": [
 {"awb": "AX100", "events": [
   {"code": "PU", "time": "2024-01-10T09:00:00Z", "location": "Shanghai, CN"},
   {"code": "DP", "time": "2024-01-10T20:00:00Z", "location": "Shanghai, CN"},
   {"code": "AR", "time": "2024-01-12T06:00:00Z", "location": "Los Angeles, US"},
   {"code": "CR", "time": "2024-01-12T18:00:00Z", "location": "Los Angeles, US"},
   {"code": "OD", "time": "2024-01-13T08:00:00Z", "location": "Los Angeles, US"},
   {"code": "DL", "time": "2024-01-13T15:30:00Z", "location": "Los Angeles, US"}]},
 {"awb": "AX101", "events": [
   {"code": "PU", "time": "2024-01-10T10:00:00Z", "location": "Shenzhen, CN"},
   {"code": "DP", "time": "2024-01-10T22:00:00Z", "location": "Shenzhen, CN"},
   {"code": "AR", "time": "2024-01-12T05:00:00Z", "location": "Los Angeles, US"},
   {"code": "CH", "time": "2024-01-12T09:00:00Z", "location": "Los Angeles, US"}]},
 {"awb": "AX102", "events": [
   {"code": "PU", "time": "2024-01-13T10:00:00Z", "location": "Shanghai, CN"},
   {"code": "XQ", "time": "2024-01-13T11:00:00Z", "location": "Shanghai, CN"},
   {"code": "DP", "time": "2024-01-13T22:00:00Z", "location": "Shanghai, CN"}]}
]}
'''

carrier_b_feed = '''
[
 {"tracking_number": "bx-200", "status": "Collected", "timestamp": 1704960000, "city": "Hamburg", "country": "DE"},
 {"tracking_number": "bx-200", "status": "In Transit", "timestamp": 1705068000, "city": "Rotterdam", "country": "NL"},
 {"tracking_number": "bx-200", "status": "In Transit", "timestamp": 1705068000, "city": "Rotterdam", "country": "NL"},
 {"tracking_number": "bx-200", "status": "At Customs", "timestamp": 1705226400, "city": "New York", "country": "US"},
 {"tracking_number": "bx-201", "status": "Collected", "timestamp": 1704531600, "city": "Munich", "country": "DE"},
 {"tracking_number": "bx-201", "status": "In Transit", "timestamp": 1704628800, "city": "Hamburg", "country": "DE"},
 {"tracking_number": "bx-201", "status": "At Customs", "timestamp": 1704812400, "city": "Santos", "country": "BR"}
]
'''

carrier_c_feed = '''
{"data": {"consignments": [
 {"ref": "CX300", "history": [
   {"event": "PICKUP", "at": "2024-01-11T09:00:00-06:00", "place": "Chicago"},
   {"event": "HUB_ARRIVAL", "at": "2024-01-11T18:00:00-06:00", "place": "Chicago"},
   {"event": "HUB_DEPARTURE", "at": "2024-01-11T22:00:00-06:00", "place": "Chicago"},
   {"event": "OUT_FOR_DELIVERY", "at": "2024-01-12T08:00:00-05:00", "place": "Atlanta"},
   {"event": "DELIVERED", "at": "2024-01-12T14:00:00-05:00", "place": "Atlanta"}]},
 {"ref": "CX301", "history": [
   {"event": "PICKUP", "at": "2024-01-12T10:00:00-06:00", "place": "Dallas"},
   {"event": "HUB_DEPARTURE", "at": "2024-01-13T07:00:00-06:00", "place": "Dallas"},
   {"event": "CUSTOMS_CLEARED", "at": "2024-01-14T12:00:00-06:00", "place": "Laredo"},
   {"event": "OUT_FOR_DELIVERY", "at": "2024-01-15T04:00:00-06:00", "place": "Monterrey"}]},
 {"ref": "CX302", "history": [
   {"event": "PICKUP", "at": "2024-01-14T09:00:00-05:00", "place": "Boston"},
   {"event": "HUB_ARRIVAL", "at": "2024-01-14T20:00:00-05:00", "place": "Boston"}]}
]}}
'''

customs_feed = '''
{"declarations": [
 {"shipment_ref": "AX-100", "hs_code": "8517.13", "declared_value": 1200.0, "currency": "USD", "status": "CLEARED", "submitted_at": "2024-01-12T07:00:00Z", "released_at": "2024-01-12T17:30:00Z", "duty_amount": 96.0, "hold_reason": null},
 {"shipment_ref": "ax 101", "hs_code": "8471.30", "declared_value": 3400.0, "currency": "USD", "status": "HOLD", "submitted_at": "2024-01-12T08:00:00Z", "released_at": null, "duty_amount": null, "hold_reason": "Missing commercial invoice"},
 {"shipment_ref": "BX-200", "hs_code": "8708.29", "declared_value": 2100.0, "currency": "USD", "status": "SUBMITTED", "submitted_at": "2024-01-14T11:00:00Z", "released_at": null, "duty_amount": null, "hold_reason": null},
 {"shipment_ref": "BX201", "hs_code": "8481.80", "declared_value": 5200.0, "currency": "USD", "status": "HOLD", "submitted_at": "2024-01-09T16:00:00Z", "released_at": null, "duty_amount": null, "hold_reason": "Valuation query"},
 {"shipment_ref": "CX-301", "hs_code": "6109.10", "declared_value": 800.0, "currency": "USD", "status": "CLEARED", "submitted_at": "2024-01-13T09:00:00Z", "released_at": "2024-01-14T18:00:00Z", "duty_amount": 64.0, "hold_reason": null},
 {"shipment_ref": "ZZ-999", "hs_code": "9999.99", "declared_value": 100.0, "currency": "USD", "status": "CLEARED", "submitted_at": "2024-01-10T09:00:00Z", "released_at": "2024-01-10T12:00:00Z", "duty_amount": 5.0, "hold_reason": null}
]}
'''

AS_OF = pd.Timestamp("2024-01-15 12:00:00", tz="UTC")


def clean_id(text):
    return re.sub(r"[^A-Z0-9]", "", str(text).upper())


# ---------- 1. Parse each carrier into the SAME table shape ----------
rows = []

a = json.loads(carrier_a_feed)
for shipment in a["shipments"]:
    for e in shipment["events"]:
        rows.append({
            "shipment_id": clean_id(shipment["awb"]),
            "carrier": a["carrier"],
            "event_time": pd.to_datetime(e["time"], utc=True),
            "status_raw": e["code"],
            "location": e["location"],
        })

for r in json.loads(carrier_b_feed):
    rows.append({
        "shipment_id": clean_id(r["tracking_number"]),
        "carrier": "BetaFreight",
        "event_time": pd.to_datetime(r["timestamp"], unit="s", utc=True),
        "status_raw": r["status"],
        "location": r["city"] + ", " + r["country"],
    })

c = json.loads(carrier_c_feed)
for consignment in c["data"]["consignments"]:
    for h in consignment["history"]:
        rows.append({
            "shipment_id": clean_id(consignment["ref"]),
            "carrier": "CargoCo",
            "event_time": pd.to_datetime(h["at"], utc=True),
            "status_raw": h["event"],
            "location": h["place"],
        })

events = pd.DataFrame(rows)
received = len(events)

# ---------- 2. Remove duplicates ----------
events = events.drop_duplicates(subset=["shipment_id", "event_time", "status_raw"])
duplicates = received - len(events)

# ---------- 3. Standard statuses ----------
status_maps = {
    "AlphaExpress": {"PU": "PICKED_UP", "DP": "IN_TRANSIT", "AR": "IN_TRANSIT", "CH": "CUSTOMS_HOLD",
                     "CR": "CUSTOMS_CLEARED", "OD": "OUT_FOR_DELIVERY", "DL": "DELIVERED"},
    "BetaFreight": {"Collected": "PICKED_UP", "In Transit": "IN_TRANSIT", "At Customs": "IN_CUSTOMS"},
    "CargoCo": {"PICKUP": "PICKED_UP", "HUB_ARRIVAL": "IN_TRANSIT", "HUB_DEPARTURE": "IN_TRANSIT",
                "CUSTOMS_CLEARED": "CUSTOMS_CLEARED", "OUT_FOR_DELIVERY": "OUT_FOR_DELIVERY",
                "DELIVERED": "DELIVERED"},
}


def standard_status(row):
    return status_maps[row["carrier"]].get(row["status_raw"], "UNKNOWN")


events["status"] = events.apply(standard_status, axis=1)
events = events.sort_values(["shipment_id", "event_time"]).reset_index(drop=True)

print(f"Events received: {received} | duplicates removed: {duplicates} | unified: {len(events)}")
print("\nUNMAPPED CODES TO REVIEW")
print(events[events["status"] == "UNKNOWN"][["shipment_id", "carrier", "status_raw"]].to_string(index=False))

# ---------- 4. One row per shipment ----------
known = events[events["status"] != "UNKNOWN"]
last = known.groupby("shipment_id").tail(1).set_index("shipment_id")
current = last[["carrier", "status", "event_time", "location"]].rename(
    columns={"status": "current_status", "event_time": "last_event"})

picked_up = events[events["status"] == "PICKED_UP"].groupby("shipment_id")["event_time"].min().rename("picked_up")
delivered_at = events[events["status"] == "DELIVERED"].groupby("shipment_id")["event_time"].max().rename("delivered_at")

shipments = current.join(picked_up).join(delivered_at)
shipments["hours_since_event"] = ((AS_OF - shipments["last_event"]).dt.total_seconds() / 3600).round(1)

# ---------- 5. Shipment master and customs ----------
master = pd.DataFrame([
    {"shipment_id": "AX100", "origin": "CN", "dest": "US", "promised": "2024-01-14"},
    {"shipment_id": "AX101", "origin": "CN", "dest": "US", "promised": "2024-01-14"},
    {"shipment_id": "AX102", "origin": "CN", "dest": "US", "promised": "2024-01-18"},
    {"shipment_id": "BX200", "origin": "DE", "dest": "US", "promised": "2024-01-17"},
    {"shipment_id": "BX201", "origin": "DE", "dest": "BR", "promised": "2024-01-12"},
    {"shipment_id": "CX300", "origin": "US", "dest": "US", "promised": "2024-01-13"},
    {"shipment_id": "CX301", "origin": "US", "dest": "MX", "promised": "2024-01-16"},
    {"shipment_id": "CX302", "origin": "US", "dest": "US", "promised": "2024-01-17"},
])
master["promised"] = pd.to_datetime(master["promised"], utc=True) + pd.Timedelta(hours=23, minutes=59)
master["international"] = master["origin"] != master["dest"]

decl = pd.DataFrame(json.loads(customs_feed)["declarations"])
decl["shipment_id"] = decl["shipment_ref"].apply(clean_id)
for col in ["submitted_at", "released_at"]:
    decl[col] = pd.to_datetime(decl[col], utc=True)
decl = decl.rename(columns={"status": "customs_status"})

# ---------- 6. Merge everything ----------
view = pd.merge(master, shipments.reset_index(), on="shipment_id", how="left")
view = pd.merge(
    view,
    decl[["shipment_id", "customs_status", "hold_reason", "declared_value", "duty_amount", "submitted_at", "released_at"]],
    on="shipment_id", how="outer", indicator=True,
)

customs_end = view["released_at"].fillna(AS_OF)
view["hours_in_customs"] = ((customs_end - view["submitted_at"]).dt.total_seconds() / 3600).round(1)

# ---------- 7. Exception flags ----------
is_delivered = view["current_status"] == "DELIVERED"

view["stalled"] = (~is_delivered) & (view["hours_since_event"] > 48)
view["customs_hold"] = view["customs_status"] == "HOLD"
view["no_declaration"] = view["international"].eq(True) & view["customs_status"].isnull()
view["orphan_declaration"] = view["_merge"] == "right_only"

late_delivered = is_delivered & (view["delivered_at"] > view["promised"])
late_open = (~is_delivered) & (AS_OF > view["promised"])
view["late"] = late_delivered | late_open

# ---------- 8. Report ----------
print("\nSHIPMENT VIEW")
print(view[["shipment_id", "carrier", "current_status", "customs_status", "hours_since_event",
            "hours_in_customs"]].to_string(index=False))

flags = ["stalled", "customs_hold", "no_declaration", "late", "orphan_declaration"]
print("\nEXCEPTIONS")
for _, row in view[view[flags].any(axis=1)].iterrows():
    problems = [f for f in flags if row[f]]
    reason = f" ({row['hold_reason']})" if pd.notnull(row["hold_reason"]) else ""
    print(f"  {row['shipment_id']}: {', '.join(problems)}{reason}")

matched = view[view["_merge"] == "both"]
print(f"\nValue held in customs:           ${view.loc[view['customs_hold'], 'declared_value'].sum():,.0f}")
print(f"Duties on cleared shipments:     ${matched.loc[matched['customs_status'] == 'CLEARED', 'duty_amount'].sum():,.0f}")

view[view[flags].any(axis=1)].to_csv("shipment_exceptions.csv", index=False)