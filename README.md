# Multi-Carrier Shipment Tracking

A Python script that unifies tracking events from three carriers (each with its own JSON format, status codes, and time format) into one timeline per shipment, merges in customs declarations, and flags shipments that are stalled, late, held in customs, or missing paperwork.

## How it works
1. **Parse each carrier into the same table shape:** shipment ID, carrier, event time, raw status, and location. Carrier A sends nested events with short codes and ISO timestamps, Carrier B sends flat records with Unix timestamps, and Carrier C sends nested history with local-time offsets
2. **Clean the IDs and fix the clocks:** `AX-100` and `ax 101` become `AX100` and `AX101`, and every timestamp is converted to UTC so events from different carriers can be compared
3. **Remove duplicate events**
4. **Map every carrier's codes to one standard set of statuses** (picked up, in transit, in customs, customs hold, customs cleared, out for delivery, delivered). Codes that aren't in the map become UNKNOWN and are listed for review
5. **Build one row per shipment:** current status (from the latest known event), pickup time, delivery time, and hours since the last event
6. **Merge with a shipment master** (origin, destination, promised date) **and customs declarations.** An outer join with `indicator=True` keeps declarations that match no shipment
7. **Flag exceptions:** stalled (not delivered and no event for over 48 hours), customs hold, no declaration for an international shipment, late (delivered after the promise, or still open past it), and orphan declarations
8. **Report** the exceptions with hold reasons, the declared value held in customs, and the duties on cleared shipments, and export the exceptions to CSV

## Example results (sample data, as of 2024-01-15 12:00 UTC)

31 events received, 1 duplicate removed, 30 unified. One code is unmapped: `XQ` on AX102.

| Shipment | Carrier | Status | Customs | Hours since last event |
|----------|---------|--------|---------|------------------------|
| AX100 | AlphaExpress | DELIVERED | CLEARED | 44.5 |
| AX101 | AlphaExpress | CUSTOMS_HOLD | HOLD | 75.0 |
| AX102 | AlphaExpress | IN_TRANSIT | none | 38.0 |
| BX200 | BetaFreight | IN_CUSTOMS | SUBMITTED | 26.0 |
| BX201 | BetaFreight | IN_CUSTOMS | HOLD | 141.0 |
| CX300 | CargoCo | DELIVERED | none | 65.0 |
| CX301 | CargoCo | OUT_FOR_DELIVERY | CLEARED | 2.0 |
| CX302 | CargoCo | IN_TRANSIT | none | 11.0 |

**Exceptions:**
- **AX101:** stalled, customs hold, late (missing commercial invoice)
- **BX201:** stalled, customs hold, late (valuation query)
- **AX102:** an international shipment with no customs declaration
- **ZZ999:** a customs declaration that matches no shipment

Value held in customs: $8,600. Duties on cleared shipments: $160.

## How to run
```bash
python shipment_tracking.py
```
This creates `shipment_exceptions.csv` in the same folder when run.

## What I learned
- Turning three different JSON structures into one table, with one small parser per source
- Converting ISO timestamps with `Z`, ISO timestamps with offsets, and Unix seconds to UTC with `pd.to_datetime(utc=True)`
- Cleaning IDs with a regular expression so the same shipment matches across systems
- Mapping each source's codes to a standard vocabulary, with a visible UNKNOWN bucket for anything unexpected
- Getting the latest event per shipment with `groupby().tail(1)` after sorting
- Combining several small Series into one row per shipment with `.join()`
- Using an outer merge with `indicator=True` to catch records that have no match
- Building True/False exception flags, and handling missing values in them with `.eq(True)`
- Fixing "now" to a constant (`AS_OF`) so the results are reproducible

## Limitations
- **Sample data only.** All shipments and declarations are fictional.
- Unmapped codes are left out when finding a shipment's current status, so a shipment whose newest event is unmapped can look stuck.
- Carrier events for shipments that aren't in the master table don't appear in the final view.
- Declared values are added up as if they were all in USD. The currency column isn't used.
- A promised date is treated as ending at 23:59 UTC, not in the destination's time zone.
- The 48-hour stall limit is the same for every shipment, whatever the route or mode.
- "Value held in customs" counts only declarations with status HOLD, not those still SUBMITTED.

## Dependencies
Requires pandas:
```bash
pip install pandas
```
