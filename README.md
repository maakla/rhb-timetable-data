# Compact RhB timetable

Public, read-only download data for a small railway display. No device firmware,
credentials, camera imagery, backups or personal settings are stored here.

Source: [Open data platform mobility Switzerland / SBB SKI](https://opentransportdata.swiss/en/cookbook/timetable-cookbook/gtfs/).
The data contains scheduled Rhätische Bahn passenger train calls and service dates.
It does not contain live vehicle positions or real-time delays/cancellations.
See `manifest.json` for source versions, validity, sizes and checksums.

## Updates

Publication is manual: there is deliberately **no GitHub Actions workflow**.
The consuming device checks the raw download weekly and keeps a validated cached
copy. It must not display scheduled trains outside this file's validity period.

Download the latest official GTFS ZIP(s) for the applicable timetable years from
the linked source into `.local/railmap/gtfs-YEAR.zip`. Python 3.9+ is sufficient:

```sh
python extract_railmap_gtfs.py 2026
python extract_railmap_gtfs.py 2027
python pack_railmap.py .local/railmap/rhb-2026.json .local/railmap/rhb-2027.json --out .
```

Use the applicable years and omit expired feeds. Review the manifest and verify the
binary before committing only `timetable.rhz` and `manifest.json`. Do not commit
downloaded national datasets. Regeneration retains actual calendar exceptions and
overnight times, merges identical numbered journeys, and rejects unsupported
frequency-based trips and missing times rather than inventing services.

## Format

All fields little-endian. `RHZ1` envelope: magic (4 bytes), uncompressed length
(uint32), CRC32 of uncompressed payload (uint32), zlib-compressed payload.
Maximum envelope size 56,000 bytes for the target device's cache.

Payload `RHT1`: magic, first/last service civil day since 1970-01-01 (uint32 each),
publication Unix timestamp (uint32); station/calendar/trip counts (uint16 each),
reserved uint16, stop-record count uint32. Then station records (Didok uint32,
longitude/latitude in millionths of a degree int32 each); calendar bitmaps with
ceil(dayCount/8) bytes each; trips (stop offset uint32, count uint16, calendar index
uint16); stop records (station index, arrival minutes, departure minutes: uint16).
Times beyond 24:00 retain their originating service day. Interpret GTFS time as
local noon minus twelve hours plus the recorded time, including on DST days.

## Attribution and terms

Timetable data: opentransportdata.swiss / SBB SKI, under the source platform's
[terms of use](https://opentransportdata.swiss/en/terms-of-use/).
This is an unofficial derived dataset; no completeness or operational guarantee.
