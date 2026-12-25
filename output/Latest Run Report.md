# North West Industrial & Logistics Availability – Run Report

Run 46 · 2026-12-25

## 1. Website coverage

15 of 19 agent websites were searched successfully.

| Agent | Status | Listings scanned | NW industrial listings kept | Brochures read | Notes |
|---|---|---:|---:|---:|---|
| JLL | Success | 533 | 39 | 38 | 39 NW industrial listings from 533 scanned |
| CBRE | Blocked | 0 | 0 | 0 | Website blocked automated access – not bypassed: www.cbre.co.uk returned a bot-protection challenge (HTTP 403) |
| Cushman & Wakefield | Success | 263 | 6 | 0 | 6 NW industrial listings from 263 scanned |
| Avison Young | Success | 693 | 46 | 0 | 46 NW industrial listings from 693 scanned |
| Williams Sillitoe | Blocked | 0 | 0 | 0 | Website blocked automated access – not bypassed: www.willsill.co.uk refused by the network proxy (host not allowed): HTTPSConnectionPool(host='www.willsill.co.uk', port=443): Max retries exceeded with url: /property-sear |
| B8 Real Estate | Success | 357 | 349 | 339 | 349 NW industrial listings from 357 scanned |
| DTRE | Success | 467 | 105 | 99 | 105 NW industrial listings from 467 scanned |
| CPP (Commercial Property Partners) | Success | 244 | 52 | 51 | 52 NW industrial listings from 244 scanned |
| BC Real Estate | Success | 82 | 75 | 64 | 75 NW industrial listings from 82 scanned |
| Davies Harrison | Success | 27 | 18 | 16 | 18 NW industrial listings from 27 scanned |
| Legat Owen | Success | 231 | 206 | 0 | 206 NW industrial listings from 231 scanned |
| Lambert Smith Hampton | Success | 337 | 2 | 0 | 2 NW industrial listings from 337 scanned |
| Savills | Success | 122 | 114 | 111 | 114 NW industrial listings from 122 scanned |
| Knight Frank | Failed | 0 | 0 | 0 | TimeoutError: Locator.scroll_into_view_if_needed: Timeout 30000ms exceeded.
Call log:
  - waiting for locator("[data-selenium-id=\"propertySearch-pager-nextClick\"]").first
 |
| Colliers | Blocked | 0 | 0 | 0 | Website blocked automated access – not bypassed: www.colliers.com returned a bot-protection challenge (HTTP 403) |
| Taylor Weaver | Success | 145 | 71 | 0 | 71 NW industrial listings from 145 scanned |
| LM6 | Success | 24 | 23 | 0 | 23 NW industrial listings from 24 scanned |
| Fisher German | Success | 172 | 19 | 19 | 19 NW industrial listings from 172 scanned |
| Indurent (landlord) | Partial | 479 | 145 | 0 | 145 NW industrial listings from 479 scanned; 1 page errors |

**Agents that could not be checked:**

- **CBRE** – Website blocked automated access – not bypassed: www.cbre.co.uk returned a bot-protection challenge (HTTP 403)
- **Williams Sillitoe** – Website blocked automated access – not bypassed: www.willsill.co.uk refused by the network proxy (host not allowed): HTTPSConnectionPool(host='www.willsill.co.uk', port=443): Max retries exceeded with url: /property-search/?address_keyword=&commercial_for_sale_to_rent=to_rent_for_sale&commercial_property_type=111&department=commercial (Caused by ProxyError('Unable to connect to proxy', RemoteDisconnected('Remote end closed connection without response')))
- **Knight Frank** – TimeoutError: Locator.scroll_into_view_if_needed: Timeout 30000ms exceeded.
Call log:
  - waiting for locator("[data-selenium-id=\"propertySearch-pager-nextClick\"]").first

- **Colliers** – Website blocked automated access – not bypassed: www.colliers.com returned a bot-protection challenge (HTTP 403)

## 2. Property totals

- Agent listings collected (NW industrial, after exclusions): **1,270**
- Unique properties after de-duplication: **1,056**
- Advertised available (excluding under offer): **971** properties, **44,925,037 sq ft** (max available area per property, no double counting)

| Availability status | Properties | sq ft |
|---|---:|---:|
| Available Now | 222 | 9,859,117 |
| Available at a Future Date | 103 | 2,509,051 |
| Under Construction | 27 | 1,948,174 |
| Proposed / Design and Build | 71 | 12,634,171 |
| Under Offer | 85 | 1,254,813 |
| Availability Unconfirmed | 548 | 17,974,524 |

| County | Properties | Available sq ft |
|---|---:|---:|
| Greater Manchester | 368 | 13,248,085 |
| Merseyside | 197 | 8,046,573 |
| Cheshire | 230 | 11,885,575 |
| Lancashire | 137 | 6,849,803 |
| Cumbria | 5 | 48,809 |
| North Wales | 119 | 4,846,192 |

## 3. Duplicate records

- Properties marketed by more than one of the 19 agents searched (merged into one row): **152**
- Listing pairs merged: 256 (of which flagged because sizes differ: 21)
- Ambiguous pairs left separate and flagged for manual checking: **326**
- Records excluded from floor-space totals to avoid double counting: 68
- Records with conflicting information between agents (flagged): 152

Most common joint instructions:

- B8 Real Estate + Savills: 24
- B8 Real Estate + Indurent (landlord): 12
- B8 Real Estate + DTRE: 11
- B8 Real Estate + DTRE + Indurent (landlord): 11
- B8 Real Estate + Legat Owen: 11
- B8 Real Estate + JLL: 10
- B8 Real Estate + CPP (Commercial Property Partners): 9
- B8 Real Estate + BC Real Estate: 7
- Avison Young + B8 Real Estate: 4
- DTRE + Indurent (landlord): 3

## 4. Missing information (share of unique properties where not disclosed)

| Field | Not disclosed | % |
|---|---:|---:|
| Full postcode | 37 | 4% |
| Floor area | 29 | 3% |
| Eaves height | 434 | 41% |
| Dock-level doors | 901 | 85% |
| Level-access doors | 742 | 70% |
| Yard depth | 922 | 87% |
| Site area | 964 | 91% |
| Power supply | 559 | 53% |
| EPC rating | 762 | 72% |
| BREEAM rating | 884 | 84% |
| Sprinklers | 1031 | 98% |
| Availability date | 696 | 66% |
| Rent £psf | 844 | 80% |
| Freehold price | 944 | 89% |
| Warehouse area | 964 | 91% |
| Office area | 968 | 92% |
| PDF brochure link | 30 | 3% |
| Agent contacts | 1 | 0% |

## 5. Changes since previous search

- Changed: 19
- Re-listed: 6
- New: 1
- Removed: 4
- Not re-checked: 31

## 6. Exclusions applied

| Agent | Reason | Listings |
|---|---|---:|
| Avison Young | Outside North West coverage | 577 |
| Avison Young | Not industrial | 68 |
| Avison Young | Land / open storage only | 2 |
| B8 Real Estate | Not industrial | 6 |
| B8 Real Estate | Outside North West coverage | 2 |
| BC Real Estate | Land / open storage without a building or design-and-build proposal | 4 |
| BC Real Estate | Outside North West coverage | 3 |
| CPP (Commercial Property Partners) | Outside North West coverage | 192 |
| Cushman & Wakefield | Outside North West coverage | 257 |
| DTRE | Outside North West coverage | 360 |
| DTRE | Not industrial | 1 |
| DTRE | Land / open storage without a building or design-and-build proposal | 1 |
| Davies Harrison | Outside North West coverage | 7 |
| Davies Harrison | Investment sale without occupier availability | 2 |
| Fisher German | Outside North West coverage | 153 |
| Indurent (landlord) | Outside North West coverage | 333 |
| Indurent (landlord) | Detail page could not be processed | 1 |
| JLL | Outside North West coverage | 491 |
| JLL | Not industrial | 3 |
| LM6 | Not industrial | 1 |
| Lambert Smith Hampton | Outside North West coverage | 276 |
| Lambert Smith Hampton | Not industrial | 59 |
| Legat Owen | Outside North West coverage | 13 |
| Legat Owen | Land / open storage without a building or design-and-build proposal | 10 |
| Legat Owen | Investment sale without occupier availability | 2 |
| Savills | Land / open storage without a building or design-and-build proposal | 5 |
| Savills | Outside North West coverage | 3 |
| Taylor Weaver | Not industrial | 74 |

## 7. Known limitations

- CBRE (cbre.co.uk) and Colliers (colliers.com) present a Cloudflare bot challenge to automated clients. It was not bypassed, so their instructions appear only where another searched agent markets the same property jointly.
- Knight Frank and Fisher German publish UK-wide industrial searches; all pages are read and only North West locations kept. Knight Frank's specification detail is limited to what its search data provides (its property pages are rendered by script).
- Indurent is a landlord, not an agency: its units are listed under 'Indurent (landlord)' and merged with the letting agents' listings where the same unit is marketed by both. Its brochures (vault.industrials.co.uk) are linked but not read.
- Novaloca and LoopNet are not searched: their terms of use prohibit commercial re-use/storage (Novaloca, without written permission) or automated access (LoopNet).
- Cushman & Wakefield is searched on cushwakeproperty.co.uk (its UK agency site); its brochures are hosted on Novaloca's file server and are linked but not read.
- CPP (Commercial Property Partners) markets property across the North West, Yorkshire and the Midlands; all its industrial and trade-counter listings were checked and only North West locations kept.
- Brochures hosted on cdn.sharplaunch.com (Avison Young) and AgencyPilot (Legat Owen, LSH, Taylor Weaver, LM6) are linked in the schedule but not read, because those hosts' robots.txt files disallow automated access. Brochures over 20 MB are also skipped.
- JLL's robots.txt disallows its search pages, so JLL listings are enumerated from its published property sitemap. Multi-unit JLL schemes load their unit-by-unit accommodation table with JavaScript; the scheme-level size range is recorded and the number of availabilities is noted.
- Davies Harrison listings do not publish postcodes; their location is taken from the address/town name and flagged '(check)'. LSH sometimes publishes only a postcode district.
- Specifications (eaves, doors, power, EPC, BREEAM, yard depth, rents) are extracted only where explicitly stated on the listing page or the first PDF brochure. Image-only brochures cannot be read. Blank = not disclosed.
- Availability status is evidence-based: 'Available Now' requires an explicit statement (e.g. 'available now', 'immediate occupation'). Advertised properties with no availability statement are classed 'Availability Unconfirmed'. Online advertisements do not guarantee present-day availability.
- Duplicate matching is deliberately conservative: different unit numbers are never merged, and uncertain matches are listed in 'Duplicate Review' rather than merged.
- Size bands use the maximum available area; divisible options are not added together.