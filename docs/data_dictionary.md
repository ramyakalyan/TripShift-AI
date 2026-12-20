# TripShift AI data dictionary

The December 19, 2026 collection is an editorial snapshot of official web pages.
The source pages were read individually through public web access. The collection
step retained original page titles, short matching phrases and concise paraphrases.
It excluded menus, advertising, promotional copy, unrelated events and testimonials.
The input is reviewed notes, rather than archived copies of websites.

## Files and units

- [Reviewed notes](../data/raw/reviewed_sources.json) store one entry per selected page and a separate failure list.
- [Travel documents](../data/processed/travel_documents.json) contain one object per reviewed URL. Use this file for future retrieval. A missing fact here may be present on a second page for the same attraction.
- [Activities](../data/processed/activities.csv) combines pages by activity_id for filtering. Multiple document IDs and URLs use the same order separated by ` | `. Dates are distinct values. Use the manifest for exact per-page dates.
- [Manifest](../data/processed/source_manifest.csv) records page identity and review status. Failed entries have no document ID. Discovery-only pages are outside the register.
- [Summary](corpus_summary.md) counts missing values after merging. CSV files use UTF-8 with a byte order mark for Windows. JSON uses UTF-8.

## Fields

|Field|Meaning|
|---|---|
|document_id|Stable TS identifier assigned to one source page. Gaps are intentional.|
|activity_id|Stable VAN or MIA identifier shared by all pages about a venue.|
|name|Display name of the attraction. The former HistoryMiami name appears in the museum history document.|
|destination, country|Travel region and country. Miami includes Miami Beach and wider Miami-Dade County. Vancouver includes the UBC area. These are travel groupings, not municipal boundaries.|
|category|Editorial activity label such as science, art or park.|
|description|Concise summary of the cited page. Subfacility hours and tour-only durations stay here.|
|setting|Editorial classification of the main visit as indoor, outdoor or mixed. A mixed venue can include exposed spaces.|
|weather_suitability, weather_basis|TripShift inference derived only from setting. No live conditions, official safety guarantees or availability checks.|
|family_friendliness|Specific family offer, intended audience or child amenity supported by the page.|
|age_restrictions|Explicit entry or accompaniment rule. Price bands and suggested playground ages do not establish entry restrictions.|
|adult_price, child_price|Admission terms as text. Keep age, residency, tax, variable pricing and group conditions. An infant exemption does not establish a price for older children.|
|currency|Destination currency code CAD or USD, even when the price is unknown.|
|duration|Typical whole-visit time when stated.|
|opening_hours|Regular local venue schedule with known exceptions. Check the live page for holidays or temporary changes.|
|accessibility|Specific services, limits or attendant policies. A single feature does not establish full accessibility.|
|source_url, domain|Official page and its hostname. Unique sources in the summary count distinct successful hostnames.|
|retrieval_date|Local review date in YYYY-MM-DD format. Rebuilding does not change it.|
|title, anchor|Source heading or page title and a short verbatim phrase checked during collection. A phrase is a locator, not proof of every fact.|
|text|Clean document with attraction and source headings and known page facts. Editorial weather labels stay out of the text.|
|status, reason|Reviewed or failed, with the problem recorded for failed attempts.|

`unknown` means the selected page or pages did not establish a value. Never treat it as zero.
Review conflicting values before combining pages. For example, the
[tourism directory](https://www.miamiandbeaches.com/l/arts-and-culture/museum-of-miami/2715)
lists a different weekly schedule from the [museum](https://museumofmiami.org/plan-your-visit/).
The corpus uses the museum schedule and excludes that directory page.

## Rebuild and refresh

From the project root in PowerShell, rebuild offline and run the tests.

```powershell
.\.venv\Scripts\python.exe src\ingestion.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For a fresh review, work through the manifest URLs in a browser. Respect site rules
and stop at login or verification barriers. Only where permitted, save public pages
as UTF-8 HTML in `data/raw/recheck/` named for their document IDs, e.g. `TS027.html`.
The optional check below flags absent files and changed phrases without publishing changes.

```powershell
.\.venv\Scripts\python.exe src\ingestion.py --check-html data\raw\recheck
```

1. Verify that each page still describes the named venue. Compare every claim, especially prices, hours, concessions and age rules. A matching phrase alone is insufficient.
2. Update the corresponding entry in reviewed_sources.json, keeping stable IDs. Update the date only for pages actually reviewed. Remove unsupported optional fields. Move inaccessible pages to the failed list with URL, attempt date and reason. Use a new document ID for a replacement URL.
3. For a new official publisher, check ownership before adding its hostname to HOSTS in the script. Keep fields for the same attraction consistent. Resolve conflicting schedules and prices using the venue's own visitor information.
4. Run the rebuild and tests above. Inspect changes in the summary and manifest before using the new snapshot. The parser strips markup from reviewed fields, normalizes whitespace and rejects duplicate documents. Editorial review handles paraphrase and meaning.

No network calls, credentials, embeddings or model services are needed to rebuild.
