# Specification: proof-of-delivery photo

- Status: approved by Owen Marsh (operations), 2026-12-14
- Ready for architecture: yes

## Why

Shops dispute about 15 deliveries a month as "never arrived" (Source: support log, September to November 2026). A signature name alone does not settle them; a photo of the parcel at the door does.

## Requirements

- REQ-1: When a delivery is flagged "photo required" by the shop, the driver attaches 1 to 3 photos when marking it delivered. Source: operations, 2026-12-14.
- REQ-2: Each photo is a JPEG or a PNG of at most 8 MB. Source: operations and the 10 MB request limit, 2026-12-14.
- REQ-3: Each photo is stored with the delivery id, the driver id and the time it was taken. Source: operations, 2026-12-14.
- REQ-4: Customer service sees the photos of a delivery in its record when a shop disputes it. Source: support lead, 2026-12-10.
- REQ-5: Photos are deleted 90 days after the delivery. Source: decision 2026-12-14.
- NFR-1: A photo of 8 MB is accepted by the service within 10 seconds of the request reaching it. Source: operations, 2026-12-14.

## Edge cases

- EDGE-1: The driver has no network at the door → the delivery is marked "delivered, photo pending" and the photo is accepted when it arrives, up to 24 hours later.
- EDGE-2: A file is not a JPEG or PNG, or is larger than 8 MB → it is refused with the reason, and the delivery stays as it was.
- EDGE-3: More than 3 photos are sent → the request is refused and nothing is stored.
- EDGE-4: A photo arrives for a delivery that is not "photo pending" or not assigned to that driver → it is refused.

## Acceptance criteria

- AC-1 (Covers: REQ-1, REQ-3): Given a "photo required" delivery, When the driver marks it delivered with 2 photos, Then it is delivered and both photos are stored with the delivery id, the driver id and the time taken.
- AC-2 (Covers: REQ-2, EDGE-2): Given a 9 MB photo or a GIF, When the driver sends it, Then it is refused with the reason and nothing is stored.
- AC-3 (Covers: REQ-4): Given a delivered parcel with photos, When customer service opens its record, Then the photos are shown.
- AC-4 (Covers: REQ-5): Given photos of a delivery made 91 days ago, When the daily jobs run, Then those photos are deleted.
- AC-5 (Covers: EDGE-1): Given a delivery marked "delivered, photo pending", When the photo arrives 3 hours later, Then it is stored and the delivery is "delivered".
- AC-6 (Covers: EDGE-3, EDGE-4): Given 4 photos, or a photo for another driver's delivery, When they are sent, Then the request is refused and nothing is stored.
- AC-7 (Covers: NFR-1): Given an 8 MB JPEG, When it reaches the service, Then it is accepted within 10 seconds.

## Out of scope

- Editing or blurring photos.
- Showing photos to the shop; only customer service sees them for now.
