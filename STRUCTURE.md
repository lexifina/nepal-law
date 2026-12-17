# Structure

Two records of the same law sit side by side: the Nepal Law Commission's official Nepali text (the authoritative
text, in folders named in Nepali) and its official English translation (in folders named in English).

| Folder | What it holds |
| --- | --- |
| `संविधान/` | नेपालको संविधान: the Constitution of Nepal in Nepali, one file per article (`art-001.md` is धारा १), with `preamble.md` and `schedules.md` |
| `संहिता/<नाम>/` | The 2017 codes in Nepali, e.g. `संहिता/मुलुकी-अपराध-संहिता/` (Criminal Code), `संहिता/मुलुकी-देवानी-संहिता/` (Civil Code) and the two procedure codes |
| `ऐन/<B.S. year>/<act no.>-<नाम>/` | Every other Act in Nepali, by the Bikram Sambat year and number it was passed under (सम्वत् २०७४ सालको ऐन नं. ३६ is `ऐन/2074/36-...`) |
| `constitution/constitution/` | The Constitution in English |
| `act/<A.D. year>/<english-name>/` | An Act in English, by the Gregorian year in the Law Commission's name for it, e.g. `act/2017/labour-act/` (the Labour Act, 2017 (2074)); `data/paths.json` maps each act id to its folder |

Each act folder holds one file per section (`sec-001.md` is दफा १ or Section 1; `sec-146-a.md` is दफा १४६क or
Section 146A), `preamble.md` and, where the Act has them, its schedules in one file (`schedules.md`). Years and
numbers in folder names use ASCII digits so they sort and can be typed; the law text keeps the publisher's digits.
No folder holds more than 1,000 entries.

On 2026-12-17 the 217 English Acts that sat at the top level (`labour-act/`, `civil-service-act/1993/2049/`) moved
into `act/<A.D. year>/<english-name>/`, beside the six already there; the Regional Development Plans (Implementation)
Act, whose name gives the years 2013 and 2056, is in `act/bs-2013/`. The move is pure renames; history before it is
under the old folders, and `tools/on.py` reads an act by its id under both.

## Dates

Each version is one commit, dated 12:00 Asia/Kathmandu on the day it took effect, which its `In-force:` trailer
repeats; `In-force-basis:` says where that day comes from:

- an Act whose cover lists amendments: the date of authentication of the latest amendment it lists (amending Acts
  commence on authentication unless they say otherwise), and the commit is credited to that amendment;
- an Act with no amendments: the day section 1 gives for its commencement, or its date of authentication when
  section 1 says it commences forthwith (तुरुन्त) or sets no other day;
- an Act whose commencement is left to a notice in the Nepal Gazette is held back, as no reliable day is known.

Bikram Sambat dates are converted to the Gregorian calendar. Git cannot store dates before 1970, so earlier versions
are stamped 1 January 1970 with the real day in the subject and in `In-force:`. No date in this repository is the day
we downloaded anything.
