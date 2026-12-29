"""Fictional demonstration parcel database.

Every record here is invented sample data created for teaching and
demonstration purposes. ParcelPilot does NOT track real shipments from
any courier. The records are plain Python dictionaries so the project
stays dependency-free and easy to extend.
"""

from __future__ import annotations

# The eight lifecycle statuses ParcelPilot knows about, in rough delivery
# order. "Delayed" and "Delivery attempted" are exceptions rather than
# stages, so they are listed at the end.
STATUSES = (
    "Order received",
    "Processing",
    "Dispatched",
    "In transit",
    "Out for delivery",
    "Delivered",
    "Delayed",
    "Delivery attempted",
)

# Progress percentage shown in the UI for each status. Delayed keeps the
# parcel where it was (here: in transit); delivery-attempted is almost done.
STATUS_PROGRESS = {
    "Order received": 10,
    "Processing": 25,
    "Dispatched": 40,
    "In transit": 60,
    "Delayed": 60,
    "Delivery attempted": 85,
    "Out for delivery": 80,
    "Delivered": 100,
}

PARCELS: list[dict] = [
    {
        "tracking_number": "PP-2026-0001",
        "recipient_name": "Ayesha Khan",
        "origin": "Karachi, Pakistan",
        "destination": "Lahore, Pakistan",
        "status": "Delivered",
        "current_location": "Lahore, Pakistan",
        "estimated_delivery_date": "2026-12-27",
        "last_updated": "2026-12-27T14:05:00+05:00",
        "history": [
            {"timestamp": "2026-12-24T09:12:00+05:00", "location": "Karachi, Pakistan", "event": "Order received"},
            {"timestamp": "2026-12-24T15:40:00+05:00", "location": "Karachi, Pakistan", "event": "Processing at dispatch centre"},
            {"timestamp": "2026-12-25T08:20:00+05:00", "location": "Karachi, Pakistan", "event": "Dispatched"},
            {"timestamp": "2026-12-26T06:55:00+05:00", "location": "Multan, Pakistan", "event": "In transit"},
            {"timestamp": "2026-12-27T09:30:00+05:00", "location": "Lahore, Pakistan", "event": "Out for delivery"},
            {"timestamp": "2026-12-27T14:05:00+05:00", "location": "Lahore, Pakistan", "event": "Delivered — signed by recipient"},
        ],
    },
    {
        "tracking_number": "PP-2026-0002",
        "recipient_name": "Bilal Ahmed",
        "origin": "Islamabad, Pakistan",
        "destination": "Karachi, Pakistan",
        "status": "In transit",
        "current_location": "Hyderabad, Pakistan",
        "estimated_delivery_date": "2026-12-31",
        "last_updated": "2026-12-29T07:45:00+05:00",
        "history": [
            {"timestamp": "2026-12-26T11:00:00+05:00", "location": "Islamabad, Pakistan", "event": "Order received"},
            {"timestamp": "2026-12-26T16:25:00+05:00", "location": "Islamabad, Pakistan", "event": "Processing at dispatch centre"},
            {"timestamp": "2026-12-27T07:10:00+05:00", "location": "Islamabad, Pakistan", "event": "Dispatched"},
            {"timestamp": "2026-12-28T19:50:00+05:00", "location": "Multan, Pakistan", "event": "In transit"},
            {"timestamp": "2026-12-29T07:45:00+05:00", "location": "Hyderabad, Pakistan", "event": "In transit — departed Multan sorting hub"},
        ],
    },
    {
        "tracking_number": "PP-2026-0003",
        "recipient_name": "Chen Wei",
        "origin": "Shenzhen, China",
        "destination": "Singapore",
        "status": "Delayed",
        "current_location": "Hong Kong sorting hub",
        "estimated_delivery_date": "2027-01-03",
        "last_updated": "2026-12-29T03:15:00+08:00",
        "history": [
            {"timestamp": "2026-12-23T10:30:00+08:00", "location": "Shenzhen, China", "event": "Order received"},
            {"timestamp": "2026-12-24T09:05:00+08:00", "location": "Shenzhen, China", "event": "Processing at dispatch centre"},
            {"timestamp": "2026-12-25T13:40:00+08:00", "location": "Shenzhen, China", "event": "Dispatched"},
            {"timestamp": "2026-12-27T22:10:00+08:00", "location": "Hong Kong sorting hub", "event": "In transit"},
            {"timestamp": "2026-12-29T03:15:00+08:00", "location": "Hong Kong sorting hub", "event": "Delayed — awaiting onward connection"},
        ],
    },
    {
        "tracking_number": "PP-2026-0004",
        "recipient_name": "Fatima Noor",
        "origin": "Dubai, UAE",
        "destination": "Karachi, Pakistan",
        "status": "Out for delivery",
        "current_location": "Karachi, Pakistan (local delivery van)",
        "estimated_delivery_date": "2026-12-29",
        "last_updated": "2026-12-29T09:20:00+05:00",
        "history": [
            {"timestamp": "2026-12-25T14:00:00+04:00", "location": "Dubai, UAE", "event": "Order received"},
            {"timestamp": "2026-12-26T08:45:00+04:00", "location": "Dubai, UAE", "event": "Processing at dispatch centre"},
            {"timestamp": "2026-12-26T20:30:00+04:00", "location": "Dubai, UAE", "event": "Dispatched"},
            {"timestamp": "2026-12-28T11:15:00+05:00", "location": "Karachi, Pakistan", "event": "In transit — arrived at destination city"},
            {"timestamp": "2026-12-29T09:20:00+05:00", "location": "Karachi, Pakistan", "event": "Out for delivery"},
        ],
    },
    {
        "tracking_number": "PP-2026-0005",
        "recipient_name": "Diego Ramírez",
        "origin": "Madrid, Spain",
        "destination": "Lisbon, Portugal",
        "status": "Delivery attempted",
        "current_location": "Lisbon, Portugal (failed delivery point)",
        "estimated_delivery_date": "2026-12-30",
        "last_updated": "2026-12-29T12:40:00+00:00",
        "history": [
            {"timestamp": "2026-12-24T10:05:00+01:00", "location": "Madrid, Spain", "event": "Order received"},
            {"timestamp": "2026-12-25T09:30:00+01:00", "location": "Madrid, Spain", "event": "Dispatched"},
            {"timestamp": "2026-12-27T15:55:00+00:00", "location": "Lisbon, Portugal", "event": "In transit"},
            {"timestamp": "2026-12-29T08:15:00+00:00", "location": "Lisbon, Portugal", "event": "Out for delivery"},
            {"timestamp": "2026-12-29T12:40:00+00:00", "location": "Lisbon, Portugal", "event": "Delivery attempted — recipient unavailable; card left"},
        ],
    },
    {
        "tracking_number": "PP-2026-0006",
        "recipient_name": "Emma Johnson",
        "origin": "Toronto, Canada",
        "destination": "New York, USA",
        "status": "Processing",
        "current_location": "Toronto, Canada",
        "estimated_delivery_date": "2027-01-05",
        "last_updated": "2026-12-29T06:00:00-05:00",
        "history": [
            {"timestamp": "2026-12-28T18:20:00-05:00", "location": "Toronto, Canada", "event": "Order received"},
            {"timestamp": "2026-12-29T06:00:00-05:00", "location": "Toronto, Canada", "event": "Processing — label created, awaiting dispatch"},
        ],
    },
    {
        "tracking_number": "PP-2026-0007",
        "recipient_name": "Hassan Ali",
        "origin": "Faisalabad, Pakistan",
        "destination": "Quetta, Pakistan",
        "status": "Dispatched",
        "current_location": "Faisalabad, Pakistan",
        "estimated_delivery_date": "2027-01-02",
        "last_updated": "2026-12-29T10:10:00+05:00",
        "history": [
            {"timestamp": "2026-12-27T13:35:00+05:00", "location": "Faisalabad, Pakistan", "event": "Order received"},
            {"timestamp": "2026-12-28T10:00:00+05:00", "location": "Faisalabad, Pakistan", "event": "Processing at dispatch centre"},
            {"timestamp": "2026-12-29T10:10:00+05:00", "location": "Faisalabad, Pakistan", "event": "Dispatched — handed to carrier"},
        ],
    },
    {
        "tracking_number": "PP-2026-0008",
        "recipient_name": "Priya Sharma",
        "origin": "Mumbai, India",
        "destination": "Delhi, India",
        "status": "Order received",
        "current_location": "Mumbai, India",
        "estimated_delivery_date": "2027-01-06",
        "last_updated": "2026-12-29T08:30:00+05:30",
        "history": [
            {"timestamp": "2026-12-29T08:30:00+05:30", "location": "Mumbai, India", "event": "Order received — awaiting processing"},
        ],
    },
]
