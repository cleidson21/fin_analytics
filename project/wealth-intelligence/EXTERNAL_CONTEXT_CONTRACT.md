# External Context Contract

**Evidência IDT FCA de 04/12/2026:** o recurso público [FCA 2026 da
CVM](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca) (ODbL) declara
PETR3/PETR4, CNPJ do emissor, mercado/administradora B3, referência
`2026-01-01`, versão e ID documental. O parser delimitado usa o cache e o
coordenador R3 existentes e o resolvedor IDT exato. `CONFIRMED` vale somente
na data de referência do documento; não habilita vínculo atual, preço,
fundamentos de 2024/2025 por ticker, posição, retenção durável ou alertas.
Sem migration, fornecedor adicional ou fallback.

**Nota de implementação de 04/12/2026:** a admissão R3-G delimitada de WEGE3
usa somente histórico ajustado diário brapi com identidade/moeda comprovadas
por probe e consultas autenticadas. DFP anual 2024/2025 e IPE 2026 são
metadados/fatos de entidade CVM; não se tornam séries BCB, preço de ativo,
vínculo a ticker nem valoração patrimonial. O registry `LOCKED` abaixo não foi
alterado. Sem fallback, persistência de cotações ou scheduler novos.

**Nota FUND, 03/12/2026:** `CvmPublicAdapter` é fonte pública delimitada sob
o coordenador/cache `MarketDataService`. DFP 2025, ITR 2026 e informe FII 2026
usam ZIP oficial com tamanho máximo, timeout, leitura de membros permitidos,
SHA-256, versão, referência e entrega. Nenhum dado pessoal é transmitido. O
registry BCB `LOCKED` permanece sem alteração; identidade CVM de entidade não
autoriza junção por ticker, preço, valoração patrimonial ou qualquer fallback.

**Nota de implementação PROV/R3-G, 03/12/2026:** o plano de implementação R3
documenta admissão delimitada de fechamento ajustado diário brapi para
Radar/Explore e bloqueios por campo. O registry BCB `LOCKED` e as normas
abaixo não foram reescritos. O legado yfinance permanece no contrato anterior;
não há fallback nem autoridade patrimonial nova.

**Nota de implementação, 03/12/2026:** RAD/TEC foram aprovadas para a retomada
de R3-G. O Radar usa somente identidade da Watchlist e estado explícito de
fonte não admitida; cálculos técnicos estão em isolamento sintético. Nenhum
campo yfinance foi promovido ao armazenamento ou aos consumidores R3. As
normas `LOCKED` abaixo e os limites BCB/SGS permanecem inalterados.

**Phase:** `10.R3-B`

**Status:** `CONTRACT APPROVED / LOCKED / VERSIONED`

**Implementation status:** `R3-B.2 APPROVED / INDEPENDENTLY VERIFIED / LOCKED /
VERSIONED`;
R3-C `IMPLEMENTED / VALIDATED / INDEPENDENTLY APPROVED / CLOSED`; R3-D.1
`CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED`; R3-D
`CLOSED / PUSHED`; R3-E.0 `CONTRACT APPROVED / INDEPENDENTLY VERIFIED /
LOCKED / CHECKPOINT AUTHORIZED`; R3-E `READY / NOT STARTED`

**Authority:** this contract derives from the approved R3-A audit, the accepted
Wealth OS architecture, the independently approved R3-B.1 remediation, and
accepted ADR-029. The user explicitly approved all ten material decisions on
2026-10-09. The user also explicitly approved the normative
`content_fingerprint_v1` amendment on 2026-10-09; independent delta review
approved it on 2026-10-10. Contract lock does not mean implementation
completion.

The user explicitly approved the R3-D.1 registry-version and UTC logical
knowledge-time decisions on 2026-10-10. Section 8.4 is the controlled
normative amendment for those decisions.

The user explicitly approved the R3-E.0 historical-revision-window and
acquisition-finalization decisions on 2026-10-11 and the Deferred Ingestion &
Acquisition Finalization V1 remediation on 2026-10-12. Section 12.1 is the
controlled documentation-only amendment and remediation addendum. It does not
implement an adapter, ingestion, provider call, scheduler, migration, or
deployment.

## 1. Purpose

R3 establishes governed, purpose-limited external economic references. It does
not create effective financial assumptions, certified portfolio values,
recommendations, AI behavior, or user-experience recomposition.

The canonical flow is:

```text
Provider
  -> Adapter
  -> Normalization and semantic classification
  -> Governed observation store
  -> Availability and freshness evaluation
  -> External reference context
  -> Purpose-limited consumer
```

No consumer may bypass this flow to call a provider, interpret provider units,
or query the observation store directly.

## 2. Decision vocabulary

This contract uses the following labels deliberately:

- `SUPPORTED BY OFFICIAL SOURCE`: verified against the provider's official
  metadata or documentation;
- `CONSISTENT WITH EXISTING CONTRACT`: follows an already accepted ADR or
  canonical owner;
- `APPROVED BY USER`: explicitly accepted on 2026-10-09;
- `PROPOSED`: a future design outside the ten decisions locked here;
- `REQUIRES USER APPROVAL`: a future material proposal not covered by this
  lock;
- `LOCKED`: already fixed by an accepted ADR or locked phase contract.

The ten decisions in section 18 are `APPROVED BY USER / LOCKED`. Future items
that still say `PROPOSED` or require a separate activation remain unlocked.

## 3. Scope

### 3.1 Locked MVP

The first operational increment is limited to official BCB/SGS observations in
the allowlisted registry:

- Selic target, SGS 432;
- effective Selic, SGS 11;
- CDI, SGS 12;
- IPCA monthly variation, SGS 433;
- USD/BRL selling exchange reference, SGS 1.

SGS 1 is a macro/reference observation only. R3 must not use it for portfolio
valuation, historical conversion, net-worth reconstruction, or replacement of
ADR-023 authority.

### 3.2 Contract-ready but deferred

BCB Focus expectations are modeled as `EXTERNAL_EXPECTATION`, but provider,
normalizer, persistence, and consumer implementation are deferred until a
separate approval. The contract must be able to represent collection date,
indicator, forecast horizon, statistic, unit, provider, availability, and
revision metadata without treating an expectation as an observation.

### 3.3 Out of scope

R3 does not implement:

- AI providers, prompts, tools, or orchestration (R4);
- Home, Goals, Planning, FIRE, Profile, or Settings recomposition (R6);
- smart prefills or automatic assumptions;
- recommendations or financial advice;
- user-specific data export to macro providers;
- live portfolio valuation or replacement of `portfolio_snapshots.patrimonio`;
- news, CVM fundamentals, IBGE/SIDRA detail, or a second yfinance integration
  in the initial MVP;
- public API or frontend behavior unless a later approved R3 task explicitly
  contracts one.

## 4. Semantic classes

The locked Smart Context taxonomy is reused, not rewritten:

- `EXTERNAL_OBSERVATION`: an observed external fact for an economic reference
  period, as delivered by an allowlisted provider;
- `EXTERNAL_EXPECTATION`: a forecast, survey result, or market expectation for
  an explicit future or target horizon.

An expectation is never normalized into an observation. Neither class is an
`ASSUMPTION`, `USER_OVERRIDE`, or governed internal fact.

## 5. Immutable observation model

The locked domain model is typed and immutable. The domain value is always a
Python `Decimal` constructed from validated lexical text. The persistence
representation is specified separately in section 8; a SQL type declaration
does not define the domain authority.

### 5.1 Required

| Field | Meaning |
|---|---|
| `provider` | Allowlisted provider identifier, initially `BCB_SGS` |
| `series_id` | Provider-native identifier, such as `432` |
| `series_concept` | Stable registry concept, never inferred from payload text |
| `semantic_class` | `EXTERNAL_OBSERVATION` or `EXTERNAL_EXPECTATION` |
| `value` | Exact Python `Decimal`; parsed from text with no float transit |
| `normalization_scale` | Fixed registry scale used by canonical value text |
| `unit` | Registry-owned semantic unit |
| `frequency` | Registry-owned economic frequency |
| `scope` | Geographic/market scope, initially `BR` |
| `reference_period_start` | Start of the economic period |
| `reference_period_end` | End of the economic period |
| `retrieved_at` | UTC timestamp of the provider response |
| `known_from` | UTC logical knowledge boundary of this committed event |
| `ingested_at` | UTC logical transaction time at which the application service accepts the content transition |
| `content_fingerprint_version` | Version of the immutable content-fingerprint formula, initially `1` |
| `content_fingerprint` | Deterministic digest of canonical semantic content; non-unique across non-consecutive historical events |
| `registry_contract_version` | Registry version under which the event was validated and accepted |
| `knowledge_sequence` | Monotonic event order inside one economic identity |
| `source_url` | Governed provider endpoint or metadata URL |
| `license_id` | Registry-owned license identifier |

### 5.2 Optional only when supplied or evidenced

| Field | Rule |
|---|---|
| `currency` | Required only when the registry proves the applicable currency; `BRL/USD` for SGS 1 only inside the approved real-era scope |
| `observed_at` | Provider event timestamp only when the source actually supplies one; it is not synthesized from a civil reference date |
| `published_at` | Present only when the provider supplies a reliable publication time |
| `provider_revision_id` | Present only when the provider supplies an official revision identifier |
| `revised_at` | Present only when the provider supplies a reliable revision time |
| `provider_decimal_places` | Present when official provider metadata declares decimal places; it is not inferred from one payload |
| `provider_value_text` | Bounded original lexical value for audit, never a raw payload dump |
| `supersedes_event_id` | Local link to the immediately prior knowledge event for the same economic identity |

The system must not invent `published_at`, `revised_at`, a revision identifier,
or a numeric quality/confidence score.

### 5.3 Status is evaluated, not financial value

Availability, economic freshness, and acquisition health are independent
dimensions:

- availability: `AVAILABLE`, `PARTIAL`, or `UNAVAILABLE`;
- freshness: `CURRENT`, `STALE`, or `UNKNOWN`.
- acquisition health: `HEALTHY`, `DEGRADED`, `FAILED`, or `UNKNOWN`.

Structured reason codes explain non-current or unavailable results. Absence is
never converted to numeric zero.

## 6. Temporal and bitemporal contract

R3 separates economic time from knowledge time.

### 6.1 Economic time

- `reference_period_start` and `reference_period_end` identify what period the
  value describes;
- a daily SGS observation uses the same civil date for start and end;
- a monthly SGS observation represents the civil month, even if the provider
  encodes its date as the first day of that month;
- provider dates are civil dates, not UTC timestamps.

### 6.2 Knowledge time

- `observed_at`, when supplied, records the provider event timestamp and does
  not replace the economic reference period;
- `retrieved_at` records, in UTC, the instant assigned by the adapter after the
  complete provider response has been received;
- `ingested_at` is the logical UTC transaction time captured once by the
  application service after the SQLite write reservation and before final
  persistence; it is not the physical commit-completion time;
- `known_from` is the logical knowledge boundary of that committed event and
  equals `ingested_at` in V1. It is never earlier than `retrieved_at`. The event
  exists and becomes visible to other connections only after commit, but the
  stored boundary is not a physical first-visibility timestamp;
- `published_at` and `revised_at` remain null when not supplied by the source.

For the initial SGS API, `known_from` is the logical transaction time of each
accepted content transition. A rollback creates no eligible knowledge event.
An older economic reference date does not backdate local knowledge. An
identical consecutive retransmission updates sync telemetry but does not create
another observation event or alter the existing event's `known_from`.

### 6.3 Consumer `as_of`

A version is eligible for a consumer query only when:

```text
reference_period_end <= consumer_as_of_date
AND known_from <= consumer_as_of_timestamp
```

If a value for August is first ingested in October, a replay as of September
must not see it. If a revised value is learned later, earlier `as_of` queries
must continue to resolve the version known at the requested time.

Resolution selects the event with the greatest `(known_from,
knowledge_sequence)` that is not later than `consumer_as_of`. The sequence is
the deterministic tie-breaker when transaction timestamps are equal.

`as_of` must be explicit at service boundaries. No provider, adapter,
repository, freshness policy, or context composer may call `date.today()` or
`datetime.now()` to manufacture a consumer boundary.

## 7. Identity, deduplication, and revisions

The economic identity is:

```text
(provider, series_id, reference_period_start, reference_period_end,
 semantic_class)
```

Three identities are distinct:

1. **Economic identity:** the tuple above; it answers which economic fact is
   being described.
2. **Content identity:** a deterministic SHA-256 `content_fingerprint` over
   canonical value text, normalization scale, unit, currency, scope, and other
   semantic content. It answers whether two payloads express the same value.
3. **Knowledge-event identity:** an opaque `observation_event_id` plus a
   monotonic `knowledge_sequence` and `known_from`. It records that the system
   learned a content transition at a specific time.

An official provider revision identifier is provenance; when present it is
stored, but it does not replace local knowledge-event identity.

Rules:

1. A consecutive retrieval whose content fingerprint equals the current head
   is an identical retransmission. It creates no knowledge event and may update
   only bounded series sync-state telemetry.
2. A changed content fingerprint creates a new immutable knowledge event; the
   prior event is not overwritten.
3. A reversion `A -> B -> A` creates three events. The third event may reuse
   A's content fingerprint, but has its own event ID, sequence, `known_from`,
   and supersedes link to B. Therefore content fingerprint is not unique over
   the full history.
4. Duplicates inside one provider response are coalesced only when their
   canonical content is identical. Conflicting duplicates are a typed provider
   inconsistency.
5. A missing period creates no numeric observation.
6. Historical resolution selects the latest eligible knowledge event, not the
   latest distinct content hash.

### 7.1 Normative `content_fingerprint_v1` amendment

`APPROVED BY USER / LOCKED`: content fingerprint version 1 closes the content
serialization gap identified at the start of R3-C without reopening any of the
ten material R3-B decisions. The hashing algorithm is:

```text
content_fingerprint_version = 1

validated = validate_against_registry(input)
normalized = normalize_decimal_and_period(validated)
canonical_json = canonical_json_v1(normalized)
hash_input = DOMAIN_PREFIX_V1 || UTF8(canonical_json)
digest = SHA256(hash_input)
content_fingerprint = "sha256:" || lowercase_hex(digest)
```

Validation against the executable series registry and normalization both occur
before hashing. Bytes from an invalid payload may have a mathematical SHA-256
digest, but that digest is never a valid domain content fingerprint.

The persisted and compared identity is the pair
`(content_fingerprint_version, content_fingerprint)`. A digest from another
version must not be compared as if it used the V1 formula.

### 7.2 Closed V1 payload

The canonical payload has exactly these eleven keys:

| Field | JSON type | Nullable |
|---|---|---|
| `provider` | string | no |
| `series_id` | string | no |
| `reference_period_start` | string | no |
| `reference_period_end` | string | no |
| `semantic_class` | string | no |
| `frequency` | string | no |
| `value_text` | string | no |
| `value_scale` | integer | no |
| `unit` | string | no |
| `currency` | string or null | yes |
| `scope` | string | no |

No required key may be omitted and no additional key is accepted. `currency`
is always present, including when its JSON value is `null`. Booleans are not
accepted as integers. Arrays, nested objects, and floats are prohibited.

The stable V1 identifiers are:

- provider: `BCB_SGS`;
- frequency: `DAILY` or `MONTHLY`;
- unit: `PERCENT_PER_YEAR`, `PERCENT_PER_DAY`,
  `PERCENT_MONTHLY_CHANGE`, or `BRL_PER_USD` as fixed by the registry series;
- scope: `BR`;
- currency: `BRL/USD` for SGS 1 in the approved real-era scope and JSON `null`
  for the other four MVP series;
- semantic class: `EXTERNAL_OBSERVATION` for all five SGS MVP series.

These values are stable identifiers, not editable labels. Unknown or
series-incompatible codes are rejected rather than silently normalized. Focus
is not part of the executable registry authorized by this amendment.

### 7.3 Decimal and period normalization

V1 uses the registry scales already locked by this contract:

| SGS series | `value_scale` |
|---:|---:|
| 432 | 2 |
| 11 | 6 |
| 12 | 6 |
| 433 | 2 |
| 1 | 4 |

Input is strict lexical text parsed directly to Python `Decimal`, never through
float. It permits no external whitespace, exponent, locale-dependent
separator, `NaN`, or infinity. Normalization adds trailing zeroes to the fixed
registry scale, converts negative zero to positive zero, and performs no
rounding. Non-zero digits beyond the registry scale are rejected. Therefore
`10.5` and `10.50` both normalize to `10.50`, while `-0.00` normalizes to
`0.00`. `value_text` in the hash is this canonical result, never the original
provider lexical representation.

Economic dates are ISO civil dates in `YYYY-MM-DD` form. A daily observation
has equal period start and end. A monthly observation has the first and last
civil day of its economic month. These dates are not converted to timestamps;
no execution clock, timezone, or timestamp enters the payload.

### 7.4 Canonical JSON and hash bytes

The normative serialization reference is:

```python
json.dumps(
    payload,
    sort_keys=True,
    ensure_ascii=False,
    separators=(",", ":"),
    allow_nan=False,
)
```

The resulting JSON has exactly the eleven keys, alphabetically ordered, with
no extra spaces, newline, or BOM. It is encoded directly as UTF-8. Financial
values remain strings, `value_scale` is a JSON integer, and non-applicable
currency is the literal JSON `null`.

`DOMAIN_PREFIX_V1` is the following byte sequence, including one final NUL
byte:

```text
FINANALYTICS/EXTERNAL_CONTEXT/CONTENT_FINGERPRINT/V1\x00
```

The four visible characters `\`, `x`, `0`, `0` do not replace the final NUL.
The normative hexadecimal bytes are:

```text
46494e414e414c59544943532f45585445524e414c5f434f4e544558542f434f4e54454e545f46494e4745525052494e542f563100
```

The prefix bytes are concatenated directly with the canonical UTF-8 JSON
bytes. There is no additional separator, newline, salt, or secret. Output is
exactly `sha256:` followed by 64 lowercase hexadecimal digits.

### 7.5 Explicitly excluded fields

The V1 hash excludes `registry_key`, `series_concept`, `provider_value_text`,
`provider_decimal_places`, `retrieved_at`, `ingested_at`, `known_from`,
`published_at`, `revised_at`, `observed_at`, `observation_event_id`,
`knowledge_sequence`, `supersedes_event_id`, `provider_revision_id`, URLs,
license, availability, economic freshness, acquisition health, execution
clock, and random identifiers. These governed facts may exist elsewhere in the
observation and provenance model; this exclusion does not remove them from the
future model.

The economic identity remains `(provider, series_id, reference_period_start,
reference_period_end, semantic_class)`, and all five fields participate in the
V1 payload. Consequently different series, periods, or normalized content have
different content fingerprints, while equivalent normalized content has the
same fingerprint inside V1. A content fingerprint is not a knowledge-event ID.

### 7.6 Normative test vectors

These are synthetic contract vectors, not claims about historical BCB values.
Each payload shown is the complete canonical JSON submitted after the V1 domain
prefix.

**Vector 1 — Selic target**

```json
{"currency":null,"frequency":"DAILY","provider":"BCB_SGS","reference_period_end":"2026-10-09","reference_period_start":"2026-10-09","scope":"BR","semantic_class":"EXTERNAL_OBSERVATION","series_id":"432","unit":"PERCENT_PER_YEAR","value_scale":2,"value_text":"10.50"}
```

```text
sha256:c6b9708c32eb552fa60322d16b793adc48d8b03b7757e975952a526d536e9022
```

**Vector 2 — negative IPCA**

```json
{"currency":null,"frequency":"MONTHLY","provider":"BCB_SGS","reference_period_end":"2026-09-30","reference_period_start":"2026-09-01","scope":"BR","semantic_class":"EXTERNAL_OBSERVATION","series_id":"433","unit":"PERCENT_MONTHLY_CHANGE","value_scale":2,"value_text":"-0.40"}
```

```text
sha256:4105c9c3f1139a0676688d53b21973a1905345e328347a5abed43a77a333a351
```

**Vector 3 — USD selling exchange reference**

```json
{"currency":"BRL/USD","frequency":"DAILY","provider":"BCB_SGS","reference_period_end":"2026-10-09","reference_period_start":"2026-10-09","scope":"BR","semantic_class":"EXTERNAL_OBSERVATION","series_id":"1","unit":"BRL_PER_USD","value_scale":4,"value_text":"5.4321"}
```

```text
sha256:71f700aeb716ea7396a2ab595ff12470858095115595fd146975852dd5f0c83d
```

The expected hashes are normative and must not be silently changed to match a
different payload. An implementation mismatch blocks R3-C as
`BLOCKED — FINGERPRINT TEST VECTOR MISMATCH` pending investigation.

### 7.7 Complementary valid and rejection vectors

Every valid complementary vector must show the complete final payload or an
unambiguous delta from a fully stated payload. Valid cases use only coherent
registry combinations. The following deltas refer unambiguously to the complete
Selic payload in normative vector 1 unless a complete payload is shown:

| Valid case | Exact input/final payload rule | Expected relation |
|---|---|---|
| construction order | construct the same eleven key/value pairs from vector 1 in reverse insertion order; the final canonical payload is exactly vector 1 | same V1 fingerprint as vector 1 |
| lexical equivalence | provider lexical input `10.5`; final normalized payload is exactly vector 1 with `value_text = "10.50"` | same V1 fingerprint as vector 1 and as lexical input `10.50` |
| different value | vector 1 with the sole delta `value_text = "10.51"` after valid normalization | valid V1 fingerprint different from vector 1 |
| different period | vector 1 with exactly `reference_period_start = "2026-10-08"` and `reference_period_end = "2026-10-08"` | valid V1 fingerprint different from vector 1 |
| negative zero | provider lexical input `-0.00`; final payload is vector 1 with the sole delta `value_text = "0.00"` | same V1 fingerprint as provider lexical input `0.00` normalized into that final payload |

The coherent different-series case uses this complete normalized payload:

```json
{"currency":null,"frequency":"DAILY","provider":"BCB_SGS","reference_period_end":"2026-10-09","reference_period_start":"2026-10-09","scope":"BR","semantic_class":"EXTERNAL_OBSERVATION","series_id":"11","unit":"PERCENT_PER_DAY","value_scale":6,"value_text":"0.052788"}
```

It is accepted as a valid V1 payload and is distinct from all three normative
payloads. No complementary hash literal becomes normative merely by being used
in implementation tests.

Rejection cases include SGS 432 with `PERCENT_PER_DAY`, SGS 432 classified as
`EXTERNAL_EXPECTATION`, SGS 11 with scale 2, incompatible currency, unknown
series, missing or extra fields, float values, and invalid scale. They expect a
structured validation exception and have no valid domain fingerprint.

### 7.8 Revision history, deduplication, and versioning

The existing historical rule remains:

```text
Event 1: A -> fingerprint A
Event 2: B -> fingerprint B
Event 3: A -> fingerprint A
```

Events 1 and 3 may share `(version, fingerprint)` but remain distinct by event
ID, knowledge sequence, `known_from`, and predecessor. Deduplication compares
only the current head of the same economic identity and uses the version plus
fingerprint pair. There is no global unique constraint on the fingerprint.
Persistence and concurrency remain R3-D responsibilities.

V1 is immutable after publication. A future V2 requires its own specification
and distinct domain prefix, persists alongside rather than overwriting V1, and
cannot participate in cross-version deduplication without an approved
transition policy. No V2 behavior is authorized here.

## 8. Persistence proposal

`APPROVED BY USER / LOCKED`: use a persistent SQLite observation store rather
than process-only cache or legacy `REAL` tables.

### 8.1 `external_observation_versions`

Conceptual minimum:

- opaque primary key;
- provider and series identifier;
- stable series concept and semantic class;
- economic-period start/end;
- exact canonical fixed-scale decimal `TEXT` plus explicit normalization scale;
- bounded original value text;
- unit and nullable currency;
- frequency and scope;
- optional publication/revision metadata;
- optional provider-observed timestamp plus required retrieved, known-from, and
  ingested UTC timestamps;
- content-fingerprint version, non-unique content fingerprint, monotonic
  knowledge sequence, and optional immediate supersedes reference;
- registry contract version under which the event was validated and accepted;
- source URL and license identifier.

Required database guarantees:

- unique `(provider, series, economic identity, knowledge_sequence)` and
  opaque event ID;
- `(content_fingerprint_version, content_fingerprint)` indexed but deliberately
  not unique, so `A -> B -> A` remains reproducible;
- checks for valid period ordering and non-empty provider/series/unit;
- checks that stored value has SQLite `TEXT` storage class, has no surrounding
  whitespace, stays within the approved lexical length, and declares the
  registry normalization scale;
- self-FK for supersession when used;
- indexes for series plus reference period and series plus `known_from`;
- no float/`REAL`, raw response payload, user/account identifier, secret, or
  provider credential.

#### 8.1.1 Decimal storage decision

`APPROVED BY USER / LOCKED`: SQLite stores the normalized value as canonical
fixed-scale `TEXT`, not `NUMERIC(38,18)`.

SQLite's `NUMERIC` is an affinity, not a fixed precision/scale guarantee. A
numeric-looking text value may be converted to `INTEGER` or approximate
binary `REAL`, and the precision/scale arguments in a type name are not
enforced by SQLite. SQLAlchemy `Numeric(asdecimal=True)` can return `Decimal`,
but when the DBAPI supplies a floating-point value the conversion cannot
recover precision that was already lost. Therefore the R3 SQLite contract must
not infer exactness from either declaration.

The approved registry owns one fixed normalization scale per series. The
adapter parses the provider string directly to `Decimal`, rejects float/JSON
number transit, non-finite/exponent/locale forms, and rejects non-zero digits
beyond the registry scale. Canonicalization may add trailing zeroes to the
fixed scale and normalizes negative zero to positive zero; it never rounds a
provider value. `provider_value_text` preserves the bounded accepted lexical
source separately.

The locked common safety envelope is at most 40 integral digits, at most 18
fractional digits, 64 ASCII characters for canonical text, and 128 bytes for
accepted provider value text. Current registry scales are narrower. Canonical
grammar is `-?(0|[1-9][0-9]{0,39})\.[0-9]{S}`, where `S` is the registry scale;
leading plus, exponent, leading zeroes, whitespace, locale separators,
non-finite values, and negative zero are rejected or canonicalized as stated.
These are security/representation bounds, not claimed economic ranges.

Database checks provide coarse defense in depth; the strict grammar, digit
bounds, series scale, and exact `Decimal` reconstruction are enforced at the
domain/repository boundary and revalidated on read. SQL lexical order is not
numeric order. R3 therefore prohibits SQL arithmetic, range predicates,
`ORDER BY value_text`, and `CAST(value_text AS NUMERIC)` as financial
authority. Numeric comparison or sorting occurs only after exact conversion to
Python `Decimal`. A future need for database-side numeric range search requires
a separate approved storage design.

Alternatives evaluated:

- **Scaled 64-bit integer:** exact only while the series-specific scaled value
  remains within SQLite's signed 64-bit range. With scale 6, for example, the
  maximum absolute unscaled magnitude is about `9.22e12`. Official metadata
  does not establish sufficient absolute bounds for every present and future
  series. It is portable only while every reader preserves the companion scale,
  so this is not the common MVP representation.
- **SQLite NUMERIC:** rejected for the MVP because affinity conversion and the
  real DBAPI/dialect path do not prove exact roundtrip across the permitted
  domain. Native fixed-decimal types may be appropriate in a future database,
  but their guarantees cannot be projected backward onto SQLite.
- **Canonical TEXT:** recommended because it preserves every accepted digit
  across close/reopen and makes conversion to `Decimal` explicit. Its lexical
  ordering limitation is an explicit query prohibition, not hidden behavior.

A future move to a database with a proven native fixed-decimal type must parse
and validate the canonical text, migrate without float transit, compare every
value exactly, and preserve unit/scale metadata. The repository boundary keeps
that portability path explicit rather than depending on SQLite coercion.

Official technical basis:

- [SQLite Datatypes](https://www.sqlite.org/datatype3.html) documents dynamic
  typing, affinity conversion, ignored type-name precision, and text collation;
- [SQLite Floating Point](https://www.sqlite.org/floatingpoint.html) documents
  binary64 approximation and the signed 64-bit integer range;
- [SQLite STRICT Tables](https://www.sqlite.org/stricttables.html) confirms that
  strict tables accept only the core storage-class names, not a fixed-precision
  `NUMERIC(p,s)` type;
- [SQLAlchemy Numeric](https://docs.sqlalchemy.org/en/20/core/type_basics.html#sqlalchemy.types.Numeric)
  documents that Decimal conversion behavior and accuracy depend on the
  DBAPI/dialect value path.

The representation separates: stored canonical value, provider unit,
provider-declared decimal places, registry normalization scale, and Python
`Decimal` precision. Daily rates are not annualized, percentage values do not
use a currency-cent scale, and no implicit rounding is permitted.

### 8.2 `external_series_sync_state`

One operational row per registry series records only:

- last attempt and last successful retrieval timestamps;
- last covered reference interval;
- bounded typed error code and HTTP status when safe;
- retry eligibility time;
- partial-coverage marker;
- registry contract version under which the operational evidence was produced
  or explicitly reconciled;
- consecutive-retransmission and accepted-transition counters when useful for
  bounded operations evidence.

It stores no financial-user data and is not observation authority. A successful
empty response may update sync state without creating a numeric observation.
The two approved conceptual tables are sufficient for immutable content-transition
history, historical replay, deduplication, last-known-good, and current sync
health. They intentionally do not retain every identical fetch attempt. If
full acquisition-event audit becomes a product or regulatory requirement, a
third append-only fetch-event structure requires separate approval rather than
overloading observation history.

### 8.3 Retention and migration

- Observation versions are retained for reproducibility; no automatic pruning
  is authorized in the MVP.
- Operational attempt detail may be bounded later, but last-success and
  coverage state must remain auditable.
- A future R3-D migration must be singular and deterministic, create empty
  structures, perform no speculative backfill, and be tested by upgrade,
  downgrade, and re-upgrade on a disposable database copy.
- Existing legacy `asset_prices`, benchmark, or `macro_indicators` SQL is not
  reused merely by name; the repository audit found no active Alembic-owned
  table that satisfies this contract.

### 8.4 Amendment R3-D.1: Registry Version & UTC Knowledge-Time V1

`CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / VERSIONED`: this
controlled amendment closes two material R3-D preflight gaps without changing the five-series
catalog, Content Fingerprint V1, the ten accepted ADR-029 decisions, or any
financial-authority boundary.

**Independent contract-delta review (2026-10-10):**
`PHASE 10.R3-D.1 — INDEPENDENT CONTRACT DELTA REVIEW APPROVED`. Reviewer:
Gemini 3.8 Flash High. The review reported 0 blocking, 0 material, 0 minor,
and 2 informational findings across eight documentation files and the reviewed
657-insertion/48-removal delta. It confirmed Registry Version V1, UTC
Persistence V1, the physical-commit limitation, ADR-029, R3-B.2, Content
Fingerprint V1, and the unchanged five SGS series. The two informational
implementation obligations are preserved below; no runtime test was executed
by this documentary review.

#### 8.4.1 External Series Registry Version V1

The normative registry version is:

```python
EXTERNAL_SERIES_REGISTRY_VERSION = 1
```

It is a positive strict integer; Python `bool` is not accepted as an integer.
V1 is immutable after publication. The value identifies the normative revision
of the catalog and its governed rules. It is independent of
`content_fingerprint_version`, Alembic revision, application version, and
deployment. R3-D must implement the executable constant; this documentation
amendment does not change `registry.py`.

An approved normative change increments the registry version when it changes
any of the following: series membership; provider or official identifier;
governed economic concept; semantic class; frequency; unit; currency; scope;
declared scale or precision; normalized historical limit; normative
provenance; eligibility; permitted use including `REFERENCE_ONLY`; an
operational policy owned by the registry; or validation behavior that changes
accepted values, periods, or field combinations.

The version does not increment for spelling correction, Markdown reformatting,
non-normative commentary, behavior-preserving refactor, test improvement,
equivalent optimization, Alembic change, application-version change, or an
isolated change to the fingerprint formula. A file edit alone is not a
normative registry revision.

R3-D must persist `registry_contract_version INTEGER NOT NULL` in both
conceptual structures. The Python boundary rejects non-integers, booleans, and
values less than one; the governed backend assigns the value, never an
external consumer.

- In `external_observation_versions`, it is the immutable version under which
  the event was validated and accepted. A later registry revision never
  overwrites the event's historical version.
- In `external_series_sync_state`, it is the version under which the
  operational evidence was produced or explicitly reconciled. Application
  startup under a newer version does not update it. Only certified acquisition
  under the current version or a future governed deterministic reconciliation
  may update it; reconciliation is not implemented by this amendment.

The registry version does not participate in the eleven-field fingerprint
payload, binary prefix, V1 JSON serialization, SHA-256 input, digest, or locked
economic identity. A registry-only version change therefore does not by itself
change a fingerprint. A change to one of the eleven semantic fields naturally
does. Provenance or operational-policy changes without a semantic payload
change do not manufacture a new economic event. Head-only deduplication and
`A -> B -> A` remain unchanged; after governed reconciliation, an identical
retransmission may update bounded telemetry without creating an event.

Current registry state never replaces the version used to accept historical
records. Append-only events, original fingerprints and fingerprint versions,
event registry versions, economic identity, `knowledge_sequence`,
`known_from`, and supersession remain preserved. Before registry V2 can be
approved, a separate contract must define retention and consultation of the V1
definition, reconstruction of V1 observations, read compatibility, typed
rejection, operational reconciliation, and tests for eligibility and semantic
changes. This amendment authorizes no future-version implementation.

If:

```text
sync_state.registry_contract_version
!= EXTERNAL_SERIES_REGISTRY_VERSION
```

then evaluation returns `acquisition_health = UNKNOWN`,
`economic_freshness = UNKNOWN`, and
`reason_code = REGISTRY_VERSION_MISMATCH` until a certified acquisition under
the current version or a governed reconciliation. The mismatch alone does not
delete observations or last-known-good, alter fingerprints or history, create
an event or zero, imply `STALE` or `UNAVAILABLE`, or trigger refresh.
Availability remains independent. If the current registry removed the series
or changed its eligibility, the specific eligibility policy applies while
history remains preserved; that condition must not be reduced to a generic
version mismatch.

Future caches whose meaning depends on the current registry definition must
include the server-resolved version in their conceptual identity:

```text
provider
registry_key
interval_start
interval_end
request_semantics
registry_contract_version
```

This applies to request coalescing, negative cache, validated-payload cache,
and an applicable R3-F reference context. Consumer-supplied versions are not
authoritative, and the observation store is not a disposable cache. No cache
is implemented by this amendment.

#### 8.4.2 UTC Persistence & Logical Knowledge-Time V1

Every persisted R3-D UTC timestamp, subject to approved field nullability, uses
SQLite `TEXT` in exactly this 27-character ASCII form:

```text
YYYY-MM-DDTHH:MM:SS.ffffffZ
```

For example, `2026-10-10T14:05:07.000123Z`. All numeric components are
zero-padded; separators occupy fixed positions; the suffix is literal `Z`; and
six microsecond digits are mandatory. Variable offsets, local time, Unix
timestamps as authority, floats, omitted precision, and silent rounding are
forbidden. Economic civil dates remain `YYYY-MM-DD` and are not converted into
timestamps.

The future Python-to-SQLite codec accepts only real `datetime` objects that are
timezone-aware with zero UTC offset. Naive datetimes, non-zero offsets, direct
unvalidated strings, incompatible types, and non-canonical representations are
rejected. External timezone conversion occurs explicitly before the governed
boundary. Persistence writes the canonical text and does not treat
`DateTime(timezone=True)` as sufficient proof on SQLite. Reading validates the
text shape, real date/time, six-digit microseconds, and UTC marker, then
reserializes and compares byte-for-byte before returning a
`datetime` in `timezone.utc`. Integrity failure produces a typed error; no
silent repair is allowed.

Lexicographic order equals chronological order only for strings previously
certified by this codec. Unknown timestamp text cannot enter temporal
comparison. This property does not apply to financial values stored as text;
those remain under Python `Decimal` authority.

`retrieved_at` is acquisition provenance: the adapter assigns it after fully
receiving the provider response. It is not an economic date, official
publication time, necessarily a provider-supplied timestamp, ingestion time,
or commit time. R3-E supplies it in the operational flow.

The application service captures `transaction_time_utc` once per transaction
attempt, as late as practical after acquiring the SQLite write reservation.
The injected clock supplies an aware UTC value and the codec validates it. V1
assigns:

```text
ingested_at = transaction_time_utc
known_from = transaction_time_utc
known_from = ingested_at
```

`ingested_at` means logical governed acceptance of a content transition into
the atomic batch. `known_from` means the logical knowledge boundary used by
bitemporal replay. They share one value but retain distinct meanings. Neither
is backdated to the economic date, derived from `published_at`, generated by a
hidden default, or asserted to equal physical commit completion or first reader
visibility.

The normative write sequence is:

```text
1. Validate the observation through the certified R3-C path.
2. Calculate Content Fingerprint V1.
3. Open the write unit of work.
4. Obtain the SQLite BEGIN IMMEDIATE reservation.
5. Read the current head for the economic identity.
6. Capture transaction_time_utc once, as late as practical.
7. Validate clock and timestamp coherence.
8. Deduplicate or allocate knowledge_sequence.
9. Insert the event when a content transition exists.
10. Update sync state.
11. Perform one commit.
```

Operational refinement may reduce the interval between time assignment and
commit without changing these invariants. Time is assigned after write
reservation and before final persistence. Repositories neither generate clock
values nor commit.

Clock coherence requires `transaction_time_utc >= retrieved_at` and, for the
same economic identity, `transaction_time_utc >= head.known_from`. Failure
produces a typed temporal-consistency error and, where applicable, rollback;
there is no clamp, provenance rewrite, silent adjustment, or accepted event.
Equal timestamps are ordered by `knowledge_sequence`; no global sequence is
required. A transaction retry rereads the head, obtains a newly assigned time,
and repeats deduplication. It never automatically reuses the aborted attempt's
timestamp.

SQLite provides transaction atomicity and isolation of uncommitted changes
under the approved configuration, but it does not expose to the application
service a physical commit instant that can be stored atomically in the event
before commit confirmation. For example:

```text
10:00:00  BEGIN IMMEDIATE
10:00:01  known_from assigned
10:00:02  INSERT
10:00:05  COMMIT completes
```

The event is invisible to other connections before commit. After commit, a
retrospective query with `consumer_as_of = 10:00:03` may select it because its
logical `known_from` is not later than the cut. V1 therefore represents
governed logical knowledge time, not exact physical commit time. It makes no
claim of zero physical retroactivity inside the transaction window, exact
first-visibility time, global causal order across series, absolute host-clock
accuracy, or physically perfect microsecond replay.

The contract can guarantee event/sync-state atomicity; existence only after
successful commit; no eligible event from rollback; SQLite writer
serialization through the approved strategy; sequence order per economic
identity; no version for a consecutive retransmission; preservation of
`A -> B -> A`; canonical UTC timestamps; logical replay; and exclusion of
events whose `known_from` is after the requested logical cut.

Bitemporal eligibility remains:

```text
reference_period_end <= consumer_as_of_date
AND known_from <= consumer_as_of_timestamp
```

Within one economic identity, selection uses
`ORDER BY known_from DESC, knowledge_sequence DESC`. Queries must define both
the identity/period head semantics and the latest eligible economic period.
They do not substitute `retrieved_at`, `today()`, or implicit `now()` for an
explicit knowledge cut.

`knowledge_sequence` starts at 1 per economic identity and increments only for
a newly committed content transition inside the serialized transaction.
Consecutive retransmission does not increment it; rollback consumes no
sequence; equal microseconds use it as the tie-breaker; and no global sequence
is created. `A -> B -> A` yields sequences 1, 2, and 3 without changing
ADR-029 deduplication.

R3-D must obtain `BEGIN IMMEDIATE` before reading the head, use one unit of
work, keep repositories commit-free, and update event plus sync state
atomically. It must prove the actual SQL/transaction behavior rather than
assuming `Session.begin()` implies `BEGIN IMMEDIATE`, use bounded timeout and
retry, reread the head after retry, and preserve history under concurrency.

The declared compatibility authority is `SQLAlchemy==2.0.21`; the R3-D.1
preflight observed `2.0.51` locally. R3-D must use APIs available in 2.0.21,
prove `BEGIN IMMEDIATE`, test in an environment compatible with the declared
pin and also the local 2.0.51 environment, and never change dependencies
silently. Inability to prove the gate blocks that implementation step or
requires explicit approval to change the pin.

**INF-R3D1-01 — SQLAlchemy / `BEGIN IMMEDIATE`:** Future R3-D executable tests
against a disposable SQLite database must prove that `BEGIN IMMEDIATE` is
physically emitted before the head read, with two independent connections,
writer serialization, one atomic transaction, rollback, bounded retry, and no
race in `knowledge_sequence` allocation. `Session.begin()` alone is not proof
that SQLite physically received `BEGIN IMMEDIATE`.

**INF-R3D1-02 — sync-state initialization:** The future first sync-state row
must set `registry_contract_version = EXTERNAL_SERIES_REGISTRY_VERSION`.
Initialization is not a successful acquisition: a never-acquired series must
retain absence-consistent evidence and must not fabricate last success, last
attempt, last valid observation, coverage, healthy, or current state. This
amendment authorizes no seed.

## 9. Refresh, economic freshness, acquisition health, and availability

No universal TTL exists. Each registry entry owns three separate evaluations:

1. **operational refresh age**, controlling when another provider call is due;
2. **economic freshness**, deciding whether evidence is sufficient to call an
   eligible observation `CURRENT`, `STALE`, or `UNKNOWN`;
3. **acquisition health**, describing whether the latest acquisition was
   `HEALTHY`, `DEGRADED`, `FAILED`, or `UNKNOWN`.

For SGS, only a successful, complete bounded query ending at the explicit
`as_of` can establish the latest provider-returned observation for that
boundary. This does not prove an undocumented publication schedule. Calendar
age, refresh due state, or a network failure alone must not label an economic
observation stale.

Evaluation rules:

- `AVAILABLE + CURRENT`: a successful complete head query proves that the
  selected eligible observation is the latest provider-returned value through
  the requested boundary;
- `AVAILABLE + STALE`: a later eligible observation is known, or a separately
  approved series-specific economic recency rule proves the selected
  observation obsolete;
- `AVAILABLE + UNKNOWN`: an eligible historical/last-known-good observation
  exists, but current evidence is insufficient to prove `CURRENT` or `STALE`;
- `PARTIAL + UNKNOWN`: only part of the requested interval was obtained, so the
  response must expose missing coverage;
- `UNAVAILABLE + UNKNOWN`: no eligible observation exists or validation failed;
- `CURRENT` never means guaranteed economic recency, publication timeliness,
  or suitability as an effective product assumption.

For target Selic, a complete query may confirm that an unchanged repeated target
is still the provider-returned head. For SGS 11, 12, and 1, weekends or holidays
without observations do not imply staleness. For monthly IPCA, absence of a
current-calendar-month observation does not imply staleness. In every case,
insufficient evidence preserves `UNKNOWN` rather than inventing a calendar.

The locked initial operational refresh intervals are six hours for daily
series and twenty-four hours for monthly series. They are call-suppression
policy, not economic truth and not a universal TTL. Later adjustment must
preserve the contract governance and corresponding tests.

## 10. Cache layers

- **Process cache:** optional short-lived request coalescing keyed by provider,
  series, interval, and registry version. Loss is harmless.
- **Observation store:** durable immutable versions and knowledge time. It is
  the governed source for replay and reference context.
- **Last-known-good:** the latest eligible stored event. Acquisition failure is
  exposed independently and does not automatically change economic freshness
  to `STALE`; freshness remains supported by prior evidence or becomes
  `UNKNOWN` when that evidence is insufficient for the requested boundary.
- **Negative cache:** short-lived typed absence/failure keyed by request
  identity. It suppresses repeated failing calls but never stores a financial
  zero and never becomes an observation.

Provider success, observation availability, and cache validity are distinct.

## 11. Provider and adapter contracts

### 11.1 Request

A typed provider request contains only:

- registry series key;
- provider-native series identifier resolved by the registry;
- inclusive civil start/end dates;
- explicit request timestamp and consumer `as_of`;
- correlation identifier safe for logs.

Callers cannot supply arbitrary URLs, units, provider names, or series IDs.

### 11.2 Response

A typed provider response contains:

- validated raw observation records as bounded date/value strings;
- response retrieval timestamp;
- covered interval and completeness marker;
- safe provider response metadata needed for rate-limit handling;
- no unbounded raw body.

### 11.3 Adapter responsibilities

The adapter:

- constructs only governed base URLs;
- enforces allowed series and provider-specific interval limits;
- validates response size, shape, dates, units, and Decimal lexical values;
- normalizes to the immutable domain type;
- classifies typed errors;
- performs bounded retry only for transient failures.

The adapter does not calculate projections, returns, inflation assumptions,
portfolio values, recommendations, or product defaults.

## 12. BCB/SGS request contract

For JSON/CSV daily-series requests from 26 March 2025 onward, official BCB
documentation requires date filters and limits each requested period to ten
years. The R3 adapter must therefore:

- always send `dataInicial` and `dataFinal` for daily series;
- treat both provider parameters as inclusive civil dates;
- split longer ranges into deterministic non-overlapping chunks of at most ten
  years, with each next chunk beginning on the civil day after the prior end;
- merge, validate, deduplicate, and sort by civil reference date;
- accept dates without observations without manufacturing values;
- expose a partial result if one or more chunks fail after bounded retry;
- cap response bytes and observation count before parsing;
- never send a request without a registry-approved series.

The exact ten-year boundary algorithm and inclusive semantics must be frozen by
fixtures and contract tests before live provider implementation.

### 12.1 Amendment R3-E.0: Historical Revision Windows & Acquisition Finalization V1

`CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / CHECKPOINT AUTHORIZED`:
the user
explicitly approved this controlled amendment on 2026-10-11 and its Deferred
Ingestion & Acquisition Finalization V1 remediation on 2026-10-12. It closes
only the ordinary historical-revisit windows, manual deep reconciliation,
first-acquisition boundary, store compatibility adapter, and conservative
acquisition-finalization contract. The remediation addresses `MAT-R3E0-01`,
`MIN-R3E0-01`, `MIN-R3E0-02`, and `INF-R3E0-01`.
Gemini 3.8 Flash High approved the targeted remediation review with 0 blocking,
0 material, 0 minor, and 2 informational findings. `MAT-R3E0-01`,
`MIN-R3E0-01`, `MIN-R3E0-02`, and `INF-R3E0-01` are resolved; the latter
remains governed by the documented conservative-coverage limitation.
`INF-R3E0-02` (scalar representation of discontinuous coverage) and
`INF-R3E0-03` (no persistent acquisition journal) remain visible V1 limitations.
It does not reopen the ten original ADR-029 decisions, R3-B.2, R3-D.1, or the
implemented R3-D persistence contract.

#### 12.1.1 Ordinary historical-revisit windows

Every eligible ordinary refresh receives one explicit civil reference date
`D`. `D` is stable for the complete acquisition and is never replaced by an
implicit wall-clock read in a later request or chunk.

For every DAILY registry series, the inclusive request window is:

```text
window_start = max(registry_normalized_floor, D - 89 days)
window_end   = D
```

This is exactly 90 civil days when the registry floor does not truncate it.
The request never precedes the normalized floor or extends after `D`. For SGS
1, the normalized floor remains exactly `1994-07-01`. Weekends and holidays
without observations remain absence, not manufactured rows. Consecutive
retransmissions are deduplicated by R3-D, while changed known-period values
create immutable historical versions. Revisions outside the window are not
claimed to have been discovered automatically.

For every MONTHLY registry series, the inclusive request window is:

```text
window_start = max(
    registry_normalized_floor,
    first_day_of_month(D - 23 calendar months),
)
window_end = D
```

Subtraction is by civil calendar months, never by a fixed day count. The window
contains the civil month of `D` and the 23 preceding civil months. The current
month's inclusion in the request does not assert that a value has been
published. Valid monthly observations retain the R3-C first-through-last civil
day economic period; missing months receive no artificial value, and monthly
rates are not accumulated or annualized automatically.

The effective final request date is explicit for every request. The requested
provider period and the independent economic/knowledge cuts of a consumer
`as_of` query are never substituted for one another. These 90-day and 24-month
revision windows are orchestration policy, not the six-hour DAILY or
twenty-four-hour MONTHLY call-suppression policy in section 9.

#### 12.1.2 Acquisition modes and manual deep reconciliation

R3-E distinguishes exactly:

1. ordinary refresh through the applicable moving window;
2. explicitly requested historical deep reconciliation; and
3. first acquisition of a series never previously acquired.

A first ordinary acquisition may use its moving window. Absence of prior
history never authorizes an automatic full-series backfill, and one successful
first request never proves complete historical coverage. A broader first
acquisition is a manual deep reconciliation with an explicit interval.

Deep reconciliation is manual, explicit, and bounded. Its request identifies
the registry series, inclusive start date, inclusive end date, and explicit
historical-reconciliation intent. It respects normalized registry floors and
BCB request limits, partitions extensive ranges into governed chunks, applies
R3-C certification, and persists only through R3-D. It preserves immutable
events, head-only consecutive deduplication, `A -> A`, `A -> B`, `A -> B -> A`,
fingerprints, and last-known-good. It is not financial authority.

Deep reconciliation never runs automatically, at startup, from a scheduler,
or as a silent whole-history fallback. Future implementation may expose only
an explicitly invoked internal method in R3-E; this amendment authorizes no
public endpoint, screen, scheduler, automatic execution, or reconciliation
run.

#### 12.1.3 Store compatibility adapter and ingestion modes

R3-E may make the approved minimal adaptation of the existing R3-D
`ExternalObservationStoreService`, without schema change or parallel store.
The conceptual ingestion interface is:

```python
ingest(
    observation,
    ...,
    acquisition_mode="immediate",
)
```

The concrete Python name and type may follow project conventions, preferably a
typed enum or `Literal`, but the only V1 meanings are `immediate` and
`deferred`. The default is `immediate`; callers are never silently converted
to deferred ingestion.

**Immediate mode** preserves the complete current R3-D behavior and legacy
consumer contract: R3-C recertification, Registry Contract Version V1,
Content Fingerprint V1, `BEGIN IMMEDIATE`, head-only deduplication, immutable
sequence and supersession, `A -> B -> A`, last-known-good, current operational
success update, refresh eligibility, event counters, and current coverage
behavior. This remediation does not modify that behavior. All 45 R3-D tests
must remain green.

**Deferred mode** is opt-in and reserved for R3-E governed acquisitions or a
future explicitly compatible consumer. It performs, within the existing
application-owned R3-D transaction: R3-C recertification; registry-version
validation; Content Fingerprint V1 recalculation; head read; transition insert
or consecutive retransmission deduplication; sequence, supersession, and LKG
maintenance; and the existing event-counter mutations. Repositories neither
commit nor create HTTP transactions.

Acceptance of one deferred observation is not completion of the acquisition.
Deferred ingestion therefore must not:

- set `last_attempt_result = SUCCESS` because a chunk or observation succeeded;
- advance `last_success_at` or `next_refresh_eligible_at` as global success;
- clear `partial_coverage` in anticipation of finalization;
- expand `coverage_start`/`coverage_end` from observation extrema;
- manufacture continuity between chunks or report the acquisition complete;
- perform HTTP, create a commit outside the application service, or change the
  current immediate-mode default.

`observations_received` continues to count observations actually processed
under the existing R3-D semantics. `accepted_transitions` increments only for
committed content transitions; consecutive identical retransmissions create no
event and retain the existing `consecutive_retransmissions` semantics. LKG may
advance atomically to a valid committed event. These event-level mutations do
not authorize global `SUCCESS`. A small future application-service adaptation
that performs them without `_record_success()` is approved; no such code is
implemented by this amendment.

#### 12.1.4 Read-only sync-state query

The same application service may expose:

```python
get_sync_state(registry_key)
```

This is a read-only lookup of the existing row under registry and
registry-version rules. It performs no HTTP, refresh, migration, `INSERT`,
`UPDATE`, counter mutation, or automatic initialization. It must not call
`ExternalSeriesSyncStateRepository.initialize()`. If no row exists, V1 returns
`None`; consumers interpret that as no persisted operational state. Creation
of a sync-state row belongs only to an authorized write transaction.

#### 12.1.5 Governed acquisition finalization

The same application service may also expose:

```python
finalize_acquisition(...)
```

Its typed request must contain enough evidence to determine the registry key,
operation-attempt identity when applicable, operational instant, originally
requested interval, completed and uncompleted chunks, intervals actually and
fully queried, global result, whole-operation empty outcome, safe failure and
HTTP metadata, and the continuous coverage that can be proved. Exact types
follow existing backend conventions and add no persisted acquisition journal.
The interface must not accept a free-form declaration of `SUCCESS` without
the corresponding completed-chunk evidence.

The finalizer exclusively publishes the global operational result:

- `SUCCESS` only when every planned chunk and complete response was received,
  every payload was validated, every accepted observation was committed or
  deduplicated, no mandatory chunk failed or remained pending, and the
  finalization transaction committed;
- `EMPTY` only when the entire operation completed validly and returned no
  economic observation; empty is not numeric zero;
- `PARTIAL` when valid work was committed but another required part failed or
  remained incomplete; valid events and LKG are preserved;
- `FAILED` when no valid result sufficient for `PARTIAL` was obtained under the
  contracted failure classification; history and LKG are preserved.

A chunk result is never published as the global result. Under one
application-owned `BEGIN IMMEDIATE` transaction, finalization may update
`last_attempt_at`, `last_attempt_result`, `last_success_at` only for global
`SUCCESS` or `EMPTY`, `partial_coverage`, permitted refresh eligibility, safe
error/HTTP metadata, and proved durable coverage. `PARTIAL` and `FAILED`
preserve the prior `last_success_at`, do not advance refresh as successful, and
do not modify append-only events or historical knowledge timestamps.

Event counters and LKG already committed by deferred ingestion are carried
forward unchanged. `finalize_acquisition(...)` inserts no observation,
increments neither `observations_received` nor `accepted_transitions`, and does
not recalculate them from HTTP totals. Repeated finalization of the same
operation must be counter-idempotent. Because V1 adds no persistent acquisition
idempotency key or journal, it does not claim exactly-once HTTP attempts or
cross-process finalization. A temporally regressive or stale finalization that
could overwrite a more recent operational conclusion must be rejected.

The persisted sync state intentionally remains bounded operational state, not
a complete fetch-event ledger. Current-operation chunk evidence belongs in the
typed finalization result. No third table, migration, or persistent attempt
journal is authorized.

#### 12.1.6 Requested, queried, observed, and durable coverage

The following concepts are independent:

- **requested interval:** civil dates the acquisition intended to request;
- **proven queried interval:** dates in chunks whose complete response was
  received and validated, including a valid empty response;
- **observed economic coverage:** economic periods for which valid certified
  observations exist.

Neither observations at two endpoints nor successful outer chunks prove an
uncompleted interval between them. If chunks A and C succeed while intervening
chunk B fails, the acquisition must not persist or report the union as one
continuous proven interval.

`coverage_start` and `coverage_end` mean successfully queried durable coverage,
not automatic economic-observation coverage. They are never expanded by
`min/max` over observation dates. Promotion requires a globally `SUCCESS` or
`EMPTY` operation whose entire declared interval is covered by fully received,
validated, gap-free chunks. Valid empty chunks participate in queried
continuity while producing no economic observation. Economic freshness remains
independent and does not become `CURRENT` automatically.

For V1, a `PARTIAL` or `FAILED` acquisition never enlarges durable coverage. If
no prior durable coverage exists, both fields remain `None`. If prior coverage
exists, it is preserved conservatively and is not treated as proof beyond its
original evidence. V1 does not arbitrarily choose the first, last, or largest
successful fragment, combine two disconnected ranges, or infer continuity from
economic endpoints.

When a globally complete operation proves one new continuous interval, that
integral interval may become the operation's durable coverage. It is not
automatically unioned with historical coverage merely because extrema touch or
overlap economically. Because the two fields cannot represent disconnected
ranges, the typed operation result preserves the additional detail. A
conservative policy that replaces the fields with the newly certified integral
interval may be adopted only if documented explicitly during implementation
and consistent with locked contracts; it must not imply that earlier events or
evidence ceased to exist.

Durable coverage must not expand through an uncompleted chunk. Outer
observations alone do not make a whole requested interval `AVAILABLE`; HTTP
success alone does not make economic freshness `CURRENT`. Valid committed
observations remain available under their own eligibility and knowledge-time
rules. A later failed attempt preserves prior certified coverage and
last-known-good without claiming the failed extension.

Legacy R3-D values may have been produced from observation extrema. They are
not retroactively reinterpreted as proof that every intermediate date was
queried, are not automatically backfilled, erased, or corrected, and do not by
themselves prove economic freshness. Deferred/finalized flows must not expand a
legacy range without sufficient continuity evidence. If a future consumer must
distinguish legacy from proved queried coverage and the existing fields are
insufficient, that is a specific future contract gate; this amendment adds no
table.

#### 12.1.7 Discontinuous and empty chunks

For requested `01/01` through `30/01`, if chunk A (`01/01`-`10/01`) succeeds,
chunk B (`11/01`-`20/01`) fails, and chunk C (`21/01`-`30/01`) succeeds, the
global result is `PARTIAL`. Valid A and C events remain, no event is fabricated
for B, LKG is preserved, no `01/01`-`30/01` coverage or global `SUCCESS` is
recorded, refresh is not advanced as successful, and the typed result identifies
the failed chunk. Without prior proved coverage the stored coverage remains
`None`; otherwise the prior range remains conservatively unchanged.

If A and C contain observations while a completely received, validated B is
the valid empty JSON array, all three chunks can support global `SUCCESS` and
continuous successfully queried coverage. B creates no observation or zero and
does not represent fictitious publication. Successfully queried coverage and
observed economic coverage remain separate.

#### 12.1.8 Crash, retry, and per-transaction atomicity

A valid empty JSON response means that a completed query returned no
observations in its window. It is neither zero, proof of permanent
nonpublication, proof that the complete series is empty, authentication
failure, loss of last-known-good, nor automatic `CURRENT` freshness.
Operational success, proven queried coverage, and observed economic coverage
are evaluated separately.

Every chunk is validated completely before its first persistence. Invalid rows
cannot be selectively ingested from an otherwise invalid chunk. In a
multichunk acquisition, valid already-committed chunks remain valid if another
chunk fails. Network failure is not economic unavailability, and failure is
never converted to zero.

Each R3-D persistence transaction remains atomic for the event and sync-state
work it owns. A multichunk acquisition may span multiple such transactions;
this contract does not promise global atomicity across all chunks. Ambiguous
commit outcomes are not blindly repeated.

If chunk A commits and the process stops before chunk B completes and before
`finalize_acquisition(...)`, A's events, event counters, and valid LKG remain.
That interrupted attempt records no new global success, coverage expansion, or
successful refresh advancement. The previously finalized operational result
may remain visible with its original timestamp, but it is not evidence that the
interrupted attempt completed. Without a persisted acquisition journal, V1
cannot reconstruct the complete in-flight attempt and promises no automatic
recovery or durable `STARTED` state.

Reprocessing preserves existing content semantics: `A -> A` is a
retransmission, `A -> B` creates a version, and `A -> B -> A` preserves three
events. A new acquisition may create new observation-processing telemetry but
must not create false historical transitions. Finalization remains counter-
idempotent and does not insert events.

`PARTIAL` or `UNKNOWN` is returned for the applicable dimension whenever the
available evidence cannot prove the stronger state. No global `SUCCESS`, full
`AVAILABLE`, or `CURRENT` result is announced before effective finalization.

#### 12.1.9 Preserved versions and unresolved operational values

Historical-revisit windows are R3-E orchestration policy. They do not change
the five-series catalog, SGS identifiers, economic metadata, units, scales,
frequencies, permitted use, normalized floors, Content Fingerprint V1, or
Registry Contract Version V1. `EXTERNAL_SERIES_REGISTRY_VERSION` remains `1`.

This amendment does not select HTTP timeout, exact retries, backoff, payload or
row limits, call rate, worker count, or automatic-execution policy. It
authorizes no scheduler, deployment, migration, active-database access, live
BCB request, public endpoint, frontend, financial engine, or financial-authority
change.

## 13. Failure taxonomy

| Failure | Retry | Result when eligible last-known-good exists | Result without it |
|---|---:|---|---|
| timeout / DNS / connection | bounded | `AVAILABLE`; acquisition `FAILED`; freshness evaluated independently | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| HTTP 429 | bounded, honor safe retry hint | `AVAILABLE`; acquisition `DEGRADED` or `FAILED`; freshness independent | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| HTTP 5xx | bounded | `AVAILABLE`; acquisition `FAILED`; freshness independent | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| permanent HTTP 4xx | no, except 408/429 | `AVAILABLE`; acquisition `FAILED` with permanent reason; freshness independent | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| invalid/malformed payload | no automatic semantic retry | `AVAILABLE`; acquisition `FAILED`; freshness independent | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| incompatible unit/series | no | do not ingest invalid content; prior eligible event may remain `AVAILABLE` with independent freshness | `UNAVAILABLE + UNKNOWN`; acquisition `FAILED` |
| missing period / empty response | no numeric observation | prior event remains historical reference; `STALE` only with positive evidence, otherwise `UNKNOWN` | `UNAVAILABLE + UNKNOWN` |
| partial chunk failure | bounded for failed chunk | `PARTIAL + UNKNOWN`; acquisition `DEGRADED` | `PARTIAL + UNKNOWN`; acquisition `DEGRADED` |
| expired process/negative cache | perform governed refresh | depends on refresh | depends on refresh |

Error objects contain a stable code, transient flag, safe HTTP status, provider,
series key, and retry time when known. Logs must not include full response
bodies, credentials, arbitrary URLs, or personal/financial payloads.

## 14. External reference context contract

`ExternalReferenceContextService` is an internal, read-only boundary. Its
conceptual request contains:

- purpose/consumer identity from a closed enum;
- allowlisted reference key;
- explicit consumer `as_of` date and timestamp;
- optional bounded history window when approved for that purpose.

Its result preserves:

- semantic class;
- exact Decimal value or explicit absence;
- concept, unit, currency, frequency, and scope;
- provider-declared precision and normalization scale;
- economic period and knowledge time;
- provider/source/license metadata;
- availability, freshness, completeness, and reason code.

The service delegates to domain/repository/provider boundaries. It contains no
SQL, provider-specific parsing, effective-input selection, financial formula,
user-financial write, or internal HTTP call to FINANALYTICS APIs.

Consumers receive only purpose-allowlisted references. A reference result never
mutates an engine request and never implies “use this value.”

## 15. Financial authority boundaries

### Portfolio

ADR-023 remains locked. `portfolio_snapshots.patrimonio` remains the aggregate
investment-wealth authority. External quotes or FX must not recalculate it.

### Planning and FIRE

Macro observations may become labeled references in a future approved R6
experience. They are not effective inflation, return, contribution, spending,
or withdrawal-rate inputs. Current request schemas and engines remain unchanged.

### Goals and Health

R3 does not modify Goal amount/contribution/deadline or Health income, expense,
cashflow, savings amount, or savings rate.

### Smart Financial Context

ADR-028 and the locked R2 feature allowlists remain unchanged. R2/R3 composition
requires a separately approved boundary; R3 must not edit B5/B7 allowlists.

## 16. Existing market-data boundary

ADR-006 prohibits a second yfinance system. Future R3-G work must assess and
remediate the existing `MarketDataProvider`, `YFinanceProvider`, and
`MarketDataService` boundary in place.

Known debt remains explicit:

- float-based history/provider transit;
- insufficient provenance and temporal semantics;
- process-local cache only;
- weak timeout/retry/error taxonomy;
- hard-coded USD/BRL fallback `5.0`;
- current FX applied to historical observations;
- provider licensing/personal-use limitations.

The hard-coded FX fallback is priority remediation debt, not an authorized
change in R3-B. No yfinance value becomes certified External Context authority
until its own contract, impact analysis, and regression gate are approved.

## 17. Security, privacy, and licensing

- Providers and series are allowlisted in code from the approved registry.
- Base URLs are static configuration; users cannot submit a URL or provider
  selector, preventing SSRF-style arbitrary fetches.
- Timeouts, response byte caps, observation-count caps, and bounded retries are
  mandatory.
- External payloads are untrusted and validated before normalization or logs.
- Macro requests carry no user ID, account, portfolio, transactions, Profile
  facts, token, or other personal/financial data.
- Credentials, if a future provider needs them, remain server-side settings.
- Every result carries provider and license metadata suitable for attribution.
- BCB/SGS registry entries use the portal's ODbL declaration; R3 must preserve
  attribution and recheck terms before deployment.
- Provider raw bodies and secrets are never logged or persisted.

## 18. Accepted and locked material decisions

The user explicitly accepted the following decisions on 2026-10-09 after an
independent review reported zero blocking, material, or minor findings:

1. Five-series SGS MVP, including SGS 1 as reference-only.
   The locked real-era ingestion floor for SGS 1 is 1994-07-01;
   pre-real observations remain outside normalized MVP scope.
2. Focus as contract-ready but implementation-deferred.
3. Persistent bitemporal observation store with immutable versions and separate
   sync state.
4. Canonical fixed-scale decimal `TEXT` for SQLite, with registry scale,
   locked lexical/digit bounds, explicit `Decimal` conversion, and no
   database-side numeric ordering.
5. Economic/content/knowledge-event identity supporting `A -> B -> A`.
6. Separate availability, economic freshness, and acquisition-health enums.
7. Six-hour daily and twenty-four-hour monthly operational refresh
   intervals.
8. Reordered implementation plan that places persistence/freshness before live
   provider integration.
9. R3-C/D/E/F/I as the mandatory BCB-only closure path; Focus remains
   deferred and R3-G is required before any yfinance admission but needs a
   separate legacy-impact activation decision.
10. ADR-029 as the accepted canonical lock vehicle.

The user-approved R3-E.0 amendment adds only the section 12.1 operational
orchestration and finalization contract. It preserves these ten decisions and
does not increment Registry Contract Version V1.

## 19. Mandatory future contract tests

Before implementation can be accepted, deterministic tests with no live
internet dependency must prove:

- all three complete normative V1 vectors through production code; deterministic
  construction order; `10.5`/`10.50` and negative-zero equivalence; valid
  value/period/series differences; exclusion of operational fields; strict
  missing/extra/float/registry-mismatch rejection; exact prefix/UTF-8/null/output
  representation; and `content_fingerprint_version = 1`;
- exact canonical decimal text roundtrip through SQLite 3.50.4 and SQLAlchemy
  2.0.51 (or the then-pinned real runtime), including close/reopen;
- registry-scale extremes, very small daily percentage values, sign and zero,
  trailing-zero canonicalization, over-scale rejection, and no rounding;
- `typeof(value) = 'text'`, no float transit, and no SQL numeric authority;
- `A -> B -> A` produces three events; consecutive A retransmission creates no
  event; provider-response duplicate conflict fails explicitly;
- `consumer_as_of` selects the correct event before A, at A, at B, and at the
  reverted A, including equal-timestamp sequence tie-breaking;
- late ingestion is not visible earlier, and absent `published_at` stays null;
- operational refresh due state does not itself change economic freshness;
- network/acquisition failure preserves an eligible last-known-good without
  automatically forcing `STALE` and preserves structured reasons;
- migration upgrade, downgrade, and re-upgrade on a disposable database copy,
  plus metadata parity and exact data reconstruction;
- provider tests use fixtures/mocks only, while OpenAPI and Planning, FIRE,
  Goals, Health, Portfolio, and R2 engines/contracts remain unchanged.
- R3-E window, manual-reconciliation, finalization, discontinuous-coverage,
  empty/partial/failed/interrupted-acquisition, and no-false-state tests defined
  in `TESTING_STRATEGY.md`, using mocked HTTP and disposable SQLite only.

## 20. Lock status

This document, the series registry, the implementation plan, and ADR-029 are
approved and locked as of 2026-10-09. The R3-B.2 amendment fixes
`content_fingerprint_v1` normatively and was independently verified on
2026-10-10 with 0 blocking, 0 material, 0 minor, and 2 informational findings;
the three normative vectors and V1 binary prefix were reproduced. R3-C was
subsequently implemented, validated, independently approved, and closed. The
user approved the R3-D.1 decisions on 2026-10-10; Gemini 3.8 Flash High
independently approved the eight-document contract delta. Section 8.4 is the
locked/versioned documentation-only amendment. R3-D was subsequently
implemented, validated, independently approved, closed, and pushed at baseline
`d62012413f7ec956b070c0fe21420be1f29403ff`.

The user explicitly approved the R3-E.0 decisions on 2026-10-11 and its
Deferred Ingestion & Acquisition Finalization V1 remediation on 2026-10-12.
Section 12.1 is the implemented documentation-only remediation and awaits
targeted independent re-review; it is not R3-E implementation.
Therefore:

- R3-C is `CLOSED / LOCKED`;
- R3-D.1 is `APPROVED / LOCKED / VERSIONED`;
- R3-D is `CLOSED / PUSHED`;
- R3-E.0 is `CONTRACT APPROVED / INDEPENDENTLY VERIFIED / LOCKED / CHECKPOINT AUTHORIZED`;
- R3-E is `READY / NOT STARTED`;
- R3-F is `PLANNED / NOT STARTED`;
- no schema, migration, provider, API, frontend, scheduler, engine behavior,
  active-database access, or BCB acquisition is implemented by this amendment;
- R3-B is `CONTRACT APPROVED / LOCKED / VERSIONED` and ADR-029 remains
  `ACCEPTED / LOCKED`;
- R3-B.2 is `APPROVED / INDEPENDENTLY VERIFIED / LOCKED`;
- Registry Contract Version V1, Content Fingerprint V1, UTC V1, immutable
  `A -> B -> A`, and R3-D last-known-good semantics remain unchanged.
- the administrative checkpoint is authorized; R3-E implementation remains separately gated.

## Emenda patrimonial D25–D36 — 2026-11-26

O proprietário aprovou `PATRIMONIAL_HISTORICAL_VALUATION`, finalidade
restrita à SGS 1, USD/BRL comercial de venda, para componentes elegíveis
do Registro Patrimonial. As demais finalidades R3 mantêm o uso de
referência. O diário R3 continua responsável pela taxa e sua versão.
A nova evidência de aquisição corresponde a intervalos consultados e
fica separada das observações. Assim, intervalos legados e resultados
parciais ou falhos não provam não publicação. A regra financeira e a
aquisição delimitada estão em [Fontes e autoridades](DATA_AND_SOURCE_OF_TRUTH.md#câmbio-histórico-patrimonial--d25d36-aprovadas-em-26112026).
O escopo não abre API pública, scheduler, aquisição no startup ou gate de IA.
