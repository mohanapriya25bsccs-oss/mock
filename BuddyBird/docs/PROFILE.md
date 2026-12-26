# BirdBuddy — Phase 2: User Profile (Prompt 10)

`/profile` is a personal, SQLite-backed birdwatching profile for both registered members and guests.

## Sections

| Section | Data source |
|---|---|
| **Profile hero** | Registered name (or guest display name), email / guest label, species discovered |
| **User details** | Name, email, member-since date, signed-in badge, **Sign out** (or **Create account** / **Sign in**), display name & preferences summary |
| **Your numbers** | Total sightings, species discovered, favourite birds, days birding, plus individual birds, locations, families, identifications, and guide completion |
| **Birdwatching activity** | 7-day sightings bar chart, last-30-day total, busiest weekday, top location |
| **Personal activity** | Unified timeline of sightings, AI identifications, and favourite additions with thumbnails and links |
| **Favourite birds** | Portrait cards linking to each bird's field-guide page, with sighting count and last seen date |
| **Species discovered** | Every species you've logged, with photo/portrait, visit count, and first seen date |
| **Field milestones** | Six earned/in-progress badges based on your logbook |
| **Shortcuts & recent sightings** | Dashboard, Life List, data export, splash replay, and the latest three sightings |

`models.get_profile_data()` aggregates this from `sightings`, `birds`, `favorites`, and `identifications`. `templates/profile.html` and `static/css/profile.css` render it mobile-first with responsive grids; `static/css/profile.css` is precached by service worker `birdbuddy-v11`.

## JSON API

`GET /api/profile` returns:

```json
{
  "ok": true,
  "data": {
    "user": {"id": 1, "name": "Maya Robin", "email": "maya@example.com", "created_at": "..."},
    "stats": {"total_sightings": 8, "species_seen": 8, "favorites": 3, "weekly": [...]},
    "statistics": {"days_birding": 8, "locations_count": 5, "guide_completion": 67, "top_locations": [...], "busiest_day": "..."},
    "discovered_species": [{"common_name": "...", "sighting_count": 1, "first_seen": "...", "last_seen": "..."}],
    "favorite_birds": [...],
    "activity": [{"kind": "sighting|identification|favorite", "when": "...", "title": "...", "detail": "...", "url": "..."}],
    "recent_sightings": [...],
    "recent_identifications": [...],
    "milestones": [{"icon": "...", "title": "...", "detail": "...", "earned": true}]
  }
}
```

`user` is `null` in guest mode; all logbook statistics remain available.
