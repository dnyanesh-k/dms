Doument Management System(DMS): used as the single source of truth to author, review, approve, version, and archive regulated pharmaceutical documents

In the pharmaceutical industry, every step of drug discovery, clinical trials, and manufacturing is governed by strict regulatory frameworks—primarily FDA 21 CFR Part 11 and EU GMP Annex 11 (collectively known as GxP guidelines)

### What DMS Is & Why It Exists
• The Core Purpose. DMS replaces paper binders with a legally compliant digital system that enforces ALCOA+ data integrity principles (Attributable, Legible, Contemporaneous, Original, Accurate, Complete, Consistent, Enduring, and Available).
• Immutable Audit Trails. Every document view, edit, approval, and electronic signature is cryptographically timestamped.
• Strict Lifecycle States. Documents do not simply get "uploaded." They move through rigid states: Draft → In Review → Approved → Effective → Superseded → Obsolete/Retired.

### Primary Use Cases & Document Types
DMS manages thousands of interconnected, heavily cross-referenced controlled documents across three main pillars:
• Quality & Manufacturing (GMP). Standard Operating Procedures (SOPs), Work Instructions (WIs), Master Batch Records (MBRs), Deviation & CAPA (Corrective and Preventive Action) reports, and equipment calibration logs.
• Clinical & Regulatory (GCP / Regulatory Affairs). Clinical trial protocols, Investigator’s Brochures, Chemistry, Manufacturing, and Controls (CMC) dossiers, and FDA/EMA submission packages.
• Laboratory & Validation (GLP / CSV). Analytical test methods, stability study protocols, and Computer System Validation (CSV) test scripts.

### Who Uses DMS (User Personas & Access Boundaries)
Understanding who queries the system dictates your RAG's Role-Based Access Control (RBAC) and Metadata Filtering:
• Manufacturing Operators & Lab Analysts. Need immediate, unambiguous answers on the shop floor (e.g., "What is the exact pH tolerance during Step 4 of Batch Record XYZ?"). They must never see Draft or Superseded documents.
• Quality Assurance (QA) & Compliance Auditors. Compare current SOPs against historical/superseded versions during FDA inspections or deviation investigations (e.g., "How did SOP-104 change between Version 3.0 and Version 4.0?").
• Regulatory & Clinical Authors. Search across global templates, clinical protocols, and regional regulatory guidelines (US vs. EU vs. APAC) to draft new submissions without duplicating existing work.
• Document Control & IT Admins. Manage retention schedules, site-level permissions, and system validation.



### The Problem Statement (Why DMS Needs a Production RAG)

While DMS is exceptional at compliance and storage, it is notoriously poor at information retrieval:
1. Keyword-Only Search Friction. Legacy DMS search relies on exact metadata tags or basic keyword matching. If an operator searches for "centrifuge cleaning failure" instead of the exact SOP title "Equipment Sanitization Deviation Protocol," search fails.
2. Dense Cross-Referencing ("SOP Spaghetti"). A single manufacturing SOP might reference 15 other SOPs, 4 test methods, and 2 regulatory policies. Users waste hours clicking through nested PDFs to piece together one complete workflow.
3. High Cost of Hallucination or Stale Data. In pharma, following an outdated SOP or hallucinating a dosage/temperature limit causes batch destruction, patient safety risks, or FDA warning letters.
4. Global & Site-Specific Nuances. Merck operates across global sites (US, Europe, India, etc.). A procedure valid for a biologics plant in Rahway may differ from a packaging line in another region.

```
enterprise-rag-assistant/
├── .github/workflows/       # CI/CD pipelines (linting, RAGAS eval gates, Docker build)
├── deploy/                  # Kubernetes manifests, Helm charts, or ArgoCD configs
├── docs/                    # Architecture diagrams and design decision records (ADRs)
├── evals/                   # Golden dataset (JSON/CSV) and RAGAS evaluation scripts
├── src/
│   ├── api/                 # FastAPI routers, Pydantic schemas, middleware
│   ├── ingestion/           # Document parsing, chunking, FastEmbed pipelines
│   ├── retrieval/           # pgvector hybrid search, reranking, LiteLLM routing
│   └── mcp_server/          # FastMCP tools and auth handlers
├── tests/                   # Unit and integration tests (pytest)
├── .env.example             # Template of required environment variables (NEVER commit .env)
├── docker-compose.yml       # One-command local setup (App + Postgres/pgvector)
├── Dockerfile               # Multi-stage production container build
└── README.md                # Your primary interview pitch

```