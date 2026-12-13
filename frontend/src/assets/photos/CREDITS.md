# Image credits and licences (PRIV-006)

Every image shipped with the frontend, where it came from and what we may do with it. **Before launch, every
"to confirm" must be filled in, or the image replaced** with one Egyptora may use commercially (own photography,
a licensed stock photo, or an AI image whose tool's terms allow commercial use). `tests/test_image_credits.py`
fails if an image in this folder isn't listed here.

Note: `frontend/src/lib/photos.ts` says these photos were "generated in Figma as placeholders until we have
licensed photography" during the redesign (#27). The owner wasn't sure of every image's source (2026-12-13), so
each one stays "to confirm" until it is checked. AI-generated images of real monuments are fine as illustrations.
The hotel photos (`hotel-1` to `hotel-4`) are shown for hotels that have no photo of their own: before launch,
give every hotel its real photos or mark the fallback as an illustration, so travelers don't take it for the hotel.

## Photos (`frontend/src/assets/photos/`)

| File | Size | Used for | Source | Licence / commercial use |
|---|---|---|---|---|
| `abu-simbel.webp` | 900×675 | City and place fallback photo (Abu Simbel) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `alexandria.webp` | 900×675 | City and place fallback photo (Alexandria) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `aswan.webp` | 720×1280 | City and place fallback photo (Aswan) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `cairo.webp` | 720×1280 | City and place fallback photo (Cairo) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `dahab.webp` | 900×675 | City and place fallback photo (Dahab) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `fayoum.webp` | 900×675 | City and place fallback photo (Fayoum) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `giza.webp` | 720×1280 | City and place fallback photo (Giza) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hero.webp` | 1600×900 | Landing page hero | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hotel-1.webp` | 900×675 | Hotel fallback photo | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hotel-2.webp` | 900×675 | Hotel fallback photo | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hotel-3.webp` | 900×675 | Hotel fallback photo | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hotel-4.webp` | 900×675 | Hotel fallback photo | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `hurghada.webp` | 720×1280 | City and place fallback photo (Hurghada) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `luxor.webp` | 720×1280 | City and place fallback photo (Luxor) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `museum.webp` | 900×675 | Museums | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `nile.webp` | 1600×900 | Nile and cruise stops | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `philae.webp` | 675×900 | Philae | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `scan.webp` | 900×900 | Scan screen illustration | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `sharm.webp` | 900×675 | City and place fallback photo (Sharm) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |
| `siwa.webp` | 900×675 | City and place fallback photo (Siwa) | Probably AI-generated in Figma (see note) — **to confirm** | **to confirm** |

## Other images

| File | Source | Licence |
|---|---|---|
| `frontend/src/assets/logo.svg`, `frontend/public/favicon.svg` | Egyptora logo, made by the team | Egyptora's own |
| `frontend/src/assets/icons/*.svg` (51) | Exported from the team's Figma design file | **to confirm** whether drawn by the team or taken from an icon set (and that set's licence) |

## Images added by people using Egyptora

Place photos uploaded by the admin, company licences and travelers' scan photos are not part of the code. Admins
must only upload photos Egyptora may use; scan photos are used for training only with the traveler's consent
(PRIV-005).
