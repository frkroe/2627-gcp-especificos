# EDEM – Máster en IA, Big Data & Cloud 26/27 · GCP Específicos

Hands-on labs for the **GCP Específicos** sessions (2 days × 4 h). Three specialised services that connect and govern the pieces you built in previous sessions, all applied to one business: **Ciclova**, a bike-sharing system on the real stations of Valencia.

| Service | Question it answers | Day |
|---|---|---|
| **Datastream** | How do I get every change in my operational database into BigQuery, in near real time? | 1 · 16 Dec 2026 |
| **Knowledge Catalog** (formerly *Dataplex Universal Catalog*) | How do I find, describe and trust the data in my organisation? | 2 · 18 Jan 2027 |
| **Eventarc** | How do I make services react automatically when something happens (e.g. a contractor delivers a file)? | 2 · 18 Jan 2027 |

> ℹ️ **Fictional scenario.** Ciclova, its riders, trips, incidents and contractors are invented for teaching. The **station locations and capacities are real**: open data of the Ajuntament de València (*ValenBisi Disponibilidad*, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), downloaded on 5 December 2026 into `simulator/stations.csv`. This course is not affiliated with, or endorsed by, Valenbisi, its operator or the Ajuntament de València. All rider names, e-mails and phone numbers are generated (`@example.com`, `+34 000 …`, which is not a real prefix).

## The story

**Day 1 – live bikes in BigQuery.** Ciclova's operational database runs on Cloud SQL; a simulator rents and returns bikes. The operations team plans the rebalancing vans in BigQuery and needs empty and full stations **within a minute**: Datastream streams every change (CDC).

**Day 2 – "Monday morning, the numbers are wrong."** The rebalancing dashboard shows stations at 140 %. Knowledge Catalog finds the cause (search, lineage, quality scan); Eventarc then automates the contractor's monthly delivery and stops bad files before they reach BigQuery.

```mermaid
flowchart LR
    subgraph D1["Day 1"]
        J["ride-simulator<br/>(Cloud Run job)"] --> SQL[("Cloud SQL<br/>Postgres")]
        SQL -- "CDC<br/>Datastream" --> BQ1[("BigQuery<br/>cdc_public")]
    end
    subgraph D2["Day 2"]
        C["Contractor"] -- "deliveries/*.csv" --> GCS[("Cloud Storage")]
        C -- "announces the file" --> T{{"Pub/Sub"}}
        T -- "Eventarc" --> G["inventory-guard<br/>(Cloud Run)"] --> BQ2[("BigQuery<br/>inventory")]
        BQ1 --> M[("BigQuery<br/>analytics")]
        BQ2 --> M
        KC["Knowledge Catalog<br/>search · lineage · aspects · quality"] -.-> BQ1 & BQ2 & M
    end
```

## Labs

Each lab has **guided** steps (new things: full commands), **fill-in** steps (things you've done before: complete the `___`; we go through the solutions together after each lab) and **free** steps (only a goal). Optional **extras** are for those who finish early; they are never needed later.

| Day | # | Lab | Time |
|---|---|---|---|
| 1 | 1 | [Ciclova's bike system on Cloud SQL](labs/01-bike-system.md) | 5' + 30' |
| 1 | 2 | [Stream the city into BigQuery](labs/02-stream-the-city.md) | 45' |
| 1 | 3 | [What a nightly copy misses](labs/03-what-a-nightly-copy-misses.md) (ends with the **mandatory cleanup**) | 30' |
| 1 | ⭐ | [Extras, day 1](labs/extras-day1.md): delay, schema changes, append-only history, operator view, which tool, Looker Studio map | optional |
| 2 | 4 | [Investigate the wrong numbers](labs/04-investigate.md) (Knowledge Catalog) | 40' |
| 2 | 5 | [Automate and guard the delivery](labs/05-guard.md) (Eventarc; ends with the **final cleanup**) | 50' |
| 2 | ⭐ | [Extras, day 2](labs/extras-day2.md): glossary, data profile, search by aspect, quality rules, under the hood, fan-out, audit-log trigger, Terraform; E9 only with Owner rights (for later) | optional |

**Day 2 starts with** `./scripts/catch-up-day2.sh` (APIs, the day-1 tables or a snapshot of them, and the holiday's manual loads).

## Prerequisites

- Your EDEM GCP project (role **Editor**). Copy `ALIAS`, `PROJECT_ID` and `PROJECT_NUMBER` from your previous `config.env` into a new `config.env` (from `config.env.example`).
- `gcloud` (includes `bq`) logged in, `openssl` and a bash terminal (Cloud Shell works too).
- This repo: `git clone https://github.com/frkroe/2627-gcp-especificos.git`
- Familiar from previous sessions: Cloud SQL, BigQuery, Cloud Run (services and jobs), Pub/Sub.

> **Editor role:** you can't grant IAM roles, so every workload runs as the **default compute service account** (`$SA_DEFAULT`), and passwords live in your local `config.env` instead of Secret Manager. Steps that need more rights are marked **🎯 Intended**: run them, read the error, and explain it.

## Repository layout

```text
.
├── config.env.example
├── labs/                    # labs + extras for each day
├── simulator/               # ride-simulator (Cloud Run job) + the real station list
├── sql/                     # schema, users, Datastream preparation, CDC playground, teardown, BigQuery queries
├── datastream/              # stream source and destination configuration (merge + append-only)
├── data/                    # the contractor's inventories (Dec, Jan) + a snapshot of the day-1 tables
├── catalog/                 # data quality rules (Knowledge Catalog scans)
├── services/                # inventory-guard (Lab 5), delivery-notifier and label-police (extras)
├── scripts/                 # catch-up for day 2, deliver an inventory
└── terraform/               # extras E8: Lab 5 as code (with 6 bugs to fix)
```

## Costs

Cloud SQL (`db-f1-micro`) and Datastream bill every hour they exist: **delete them at the end of day 1** (Lab 3.4). There are four weeks between the two days. Everything else is serverless or tiny: Cloud Run, Eventarc, Pub/Sub, a few MB in BigQuery and Cloud Storage, and a couple of data scans.
