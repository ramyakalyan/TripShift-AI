# Local embeddings and persistent search

Each chunk becomes a list of 384 numbers representing the meaning of its text.
LangChain's HuggingFaceEmbeddings runs sentence-transformers/all-MiniLM-L6-v2
on the CPU. The pinned model revision is in [embeddings.py](../src/embeddings.py).
The first use needs the public model files. Later runs use the Hugging Face cache.
Document and query vectors are normalized to unit length.

Chroma stores the original text, metadata, vector and stable ID together in
`tripshift_travel` under `data/chroma/`. This local folder is ignored by Git.
Chroma receives explicit vectors. Streamlit does not start a build.

## Running from PowerShell

From the repository root with the project virtual environment installed, run

```powershell
.\.venv\Scripts\python.exe -m src.build_index
.\.venv\Scripts\python.exe -m src.build_index --search
```

Both commands sync the index. The second also prints three unfiltered top-three
queries. To force every vector to be recomputed, run

```powershell
.\.venv\Scripts\python.exe -m src.build_index --rebuild
```

The build expects the complete current Phase 2 export and matching source manifest.
Back up the local database before replacing the corpus. Never sync a partial export.
New or changed text and changed model signatures trigger embedding. Metadata-only changes
update in place. The sync removes stale IDs after upserts, including leftover chunks
when a document shrinks. An empty corpus is rejected. Rerun after any interrupted build.
Validation reads back the entire small collection, checks IDs, text, metadata, dimensions,
finite coordinates and vector lengths. This approach is designed for the bootcamp dataset.

## Measured local runs

|Pass|Seconds|Embedded|Reused|Total stored|
|---|---:|---:|---:|---:|
|First build|21.715|30|0|30|
|Second process|20.316|0|30|30|

Timings start inside main and include model loading, chunking, sync and validation.
They exclude dependency installation, initial model download and demo searches.
Loading the tokenizer and model still costs time on a no-change run. These figures
do not measure conversational latency.

## Raw semantic results

Score is cosine similarity (one minus cosine distance). Higher indicates a closer
vector, without guaranteeing relevance. These are the original retrieved chunks.
No location or weather filters, reranker, BM25 or LLM were applied.

### Indoor activities for children during heavy rain in Vancouver.

**1. [Science World](https://www.destinationvancouver.com/things-to-do/listings/science-world) · TS027-000 · 0.445058**

```text
# Science World (Vancouver, Canada)
## Science World | Destination Vancouver
Interactive exhibits span indoor and outdoor spaces. Visitors can watch live science demonstrations.
Accessibility: Wheelchair access, accessible washroom and parking.
```

**2. [Stanley Park](https://vancouver.ca/Parks-Recreation-Culture/Stanley-Park.aspx) · TS016-000 · 0.390159**

```text
# Stanley Park (Vancouver, Canada)
## Stanley Park | City of Vancouver
Explore the waterfront Seawall, beaches, gardens and First Nations totem poles in downtown Vancouver.
```

**3. [Vancouver Aquarium](https://vanaqua.org/visit/tickets/) · TS001-000 · 0.371496**

```text
# Vancouver Aquarium (Vancouver, Canada)
## Get Your Tickets Online | Vancouver Aquarium
Daily ticket prices vary by visit date. Advance timed tickets help secure entry.
Adult price (CAD): 41.95–57.95 plus tax (13–64)
Child price (CAD): Under 3 free. Ages 3–12 price unknown.
Duration: Typically 90–120 minutes
Accessibility: Free attendant with a full-price disability admission booked online in advance.
```

### Educational science activities for families in Miami.

**1. [Miami Children's Museum](https://www.miamichildrensmuseum.org/plan-your-visit) · TS005-000 · 0.624508**

```text
# Miami Children's Museum (Miami, USA)
## Plan Your Visit to Miami Children's Museum Today!
Interactive exhibits, performances and programs offer indoor activities. The museum specifically suggests visiting on wet or hot days.
Family friendliness: Designed for children, especially toddlers through elementary school.
Duration: Typically 2–4 hours for families
Opening hours: Daily 10:00–18:00. Closed Thanksgiving and Dec 25. Dec 24 until 16:00, Dec 31 until 14:00, Jan 1 opens noon.
Accessibility: Wheelchair access, sensory bags and autism support services.
```

**2. [Phillip and Patricia Frost Museum of Science](https://www.miamiandbeaches.com/l/attractions/phillip-and-patricia-frost-museum-of-science/3004) · TS029-000 · 0.552106**

```text
# Phillip and Patricia Frost Museum of Science (Miami, USA)
## Phillip and Patricia Frost Museum of Science | Miami & Miami Beach
The bayfront campus has indoor and outdoor areas and interactive exhibits on the Everglades.
```

**3. [Museum of Miami](https://museumofmiami.org/plan-your-visit/) · TS033-000 · 0.540790**

```text
# Museum of Miami (Miami, USA)
## Plan Your Visit | Museum of Miami
The museum’s research center requires an appointment. Groups of ten or more use separate rates.
Adult price (USD): 15 (groups up to 9)
Child price (USD): 8 (6–12), free under 6 (groups up to 9)
Opening hours: Wed–Sun 12:00–17:00, last entry 16:30. Closed Mon–Tue and selected holidays.
```

### Places to see marine animals.

**1. [Matheson Hammock Park](https://www.miamidade.gov/global/recreation/park/matheson-hammock-park.page) · TS019-000 · 0.434428**

```text
# Matheson Hammock Park (Miami, USA)
## Matheson Hammock Park
A marina and sandy beach adjoin an atoll pool. Wildlife and water quality can affect lagoon access. Pets are prohibited. Lagoon normally open daily. Times unknown.
```

**2. [Haulover Park](https://www.miamidade.gov/global/recreation/park/haulover-park.page) · TS017-000 · 0.421212**

```text
# Haulover Park (Miami, USA)
## Haulover Park
The oceanfront park has a dog park and a designated dog beach between lifeguard towers 2 and 3. Dog park and designated dog beach only, daily sunrise to sunset. General park hours unknown.
```

**3. [Vancouver Aquarium](https://www.destinationvancouver.com/things-to-do/listings/vancouver-aquarium) · TS026-000 · 0.398557**

```text
# Vancouver Aquarium (Vancouver, Canada)
## Vancouver Aquarium | Destination Vancouver
The aquarium includes an Amazon gallery, Canadian marine life and a 4D theatre.
Accessibility: Wheelchair access and accessible parking.
```

## Interpretation

Stanley Park is outdoors. The third Miami result describes admission and research
access without evidence of a science activity. Neither of the first two marine results
establishes that visitors can see marine animals. The third explicitly mentions marine life.
Treat this as an initial diagnostic. It does not establish retrieval relevance or faithfulness.
