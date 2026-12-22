# fx-pipeline

An event-driven, serverless batch Foreign Exchange (FX) ETL data pipeline built on Microsoft Azure (Free Tier) in `southafricanorth`.

Every morning at **08:00 SAST (06:00 UTC)**, an Azure Function fetches daily USD exchange rates (ZAR, EUR, GBP) from the Frankfurter API, lands the raw JSON in Azure Blob Storage (Data Lake), and automatically triggers a second function to parse, deduplicate, and load the structured records into an Azure SQL Database (Data Warehouse).

## Architecture

```text
Frankfurter API (v2)
       │
       ▼  Timer Trigger (0 0 6 * * * UTC / 08:00 SAST)
Azure Function: fetch_fx_rates
       │
       ▼  Blob Output Binding
Azure Blob Storage: washiefxraw2026 / raw-rates/{date}_rates.json  (Data Lake)
       │
       ▼  Blob Trigger (raw-rates/{name}.json)
Azure Function: process_fx_rates
       │
       ▼  pyodbc (parameterized upsert / UNIQUE constraint)
Azure SQL Database: fx-db / dbo.daily_rates  (Data Warehouse)
```


Azure Stack & Resources

- Resource Group: rg-fx-pipeline (southafricanorth)

- Data Lake: Azure Blob Storage (washiefxraw2026 → raw-rates container)

- Data Warehouse: Azure SQL Database Serverless Free Tier (fx-db on fx-sql-server, AutoPause enabled)

- Compute: Azure Functions Python v2 (washie-fx-func-2026, Linux Consumption plan)

- Monitoring: Application Insights (auto-provisioned with Function App)



Database Schema
SQL

CREATE TABLE daily_rates (
    id INT IDENTITY(1,1) PRIMARY KEY,
    rate_date DATE NOT NULL,
    base_currency VARCHAR(3) NOT NULL,
    quote_currency VARCHAR(3) NOT NULL,
    rate DECIMAL(18, 6) NOT NULL,
    ingested_at DATETIME2 DEFAULT SYSUTCDATETIME(),
    CONSTRAINT UQ_daily_rate UNIQUE (rate_date, base_currency, quote_currency)
);

Key Engineering Features

- Event-driven decoupling: Raw ingestion (fetch_fx_rates) and transformation/loading (process_fx_rates) are isolated behind Blob Storage so raw payloads are preserved for auditing or replay.

- Idempotency: Enforced at both the SQL query level (IF NOT EXISTS) and schema level (UNIQUE constraint on (rate_date, base_currency, quote_currency)).

- Zero hardcoded secrets: Database credentials are stored in Azure Function App Settings (SQL_CONNECTION_STRING).

- Cost-optimized: Built within Azure free-tier limits using Serverless SQL with AutoPause and Consumption-plan Functions.

Project Structure
├── function_app.py      # Timer & Blob trigger Azure Functions (Python v2)
├── host.json            # Azure Functions runtime & extension bundle config
├── requirements.txt     # Python dependencies (azure-functions, pyodbc)
└── .gitignore


## 1. Where does it Extract, Transform, and Load?
- Extract(E) → RATE INGESTION:
The Azure timer wakes up at 08:00 SAST and triggers fetch_fx_rates. That function requests the live exchange rates from the Frankfurter FX API and pulls the raw JSON payload into your system.

- Staging / Raw Landing → RATE STORAGE:
Before touching the data, fetch_fx_rates writes the untouched raw JSON file into Azure Blob Storage (raw-rates). This isn't strictly E, T, or L—it's your Data Lake / Landing Zone, which keeps a backup of the original API response in case anything breaks downstream.

- Transform (T) → RATE PROCESSING:
As soon as that JSON file hits Blob Storage, it triggers process_fx_rates. Inside this Python function, your code parses the JSON text into Python objects, extracts the specific fields (date, base, quote, rate), handles missing values, and skips duplicates.

- Load (L) → RATE PERSISTENCE:
Finally, process_fx_rates connects to your SQL database (fx-db) via pyodbc and inserts the clean, structured rows into daily_rates.2.

## The Data Engineering Concepts You Actually Used
Even though the code is short, you accidentally ticked off almost every major concept in a modern cloud data engineering architecture:
- Batch Processing (not Streaming): Because your timer runs once a day rather than continuously every millisecond, this is a batch pipeline—and a daily batch is standard for end-of-day FX rates.
- Event-Driven Architecture (Decoupling): Instead of having one giant script that fetches the API and writes to SQL in one go, you split it into two independent functions connected by Blob Storage. If your SQL database is temporarily paused or down, the raw JSON is still safely saved in raw-rates and nothing is lost.
- Idempotency: That's the fancy word for "if you run this pipeline twice with the exact same data, it won't create duplicate rows." You achieved this with both IF NOT EXISTS in your Python SQL query and the UNIQUE constraint on (rate_date, base_currency, quote_currency) in fx-db.
- Data Lake vs. Data Warehouse:
 - Blob Storage (raw-rates) = Data Lake: Cheap, schema-free storage for raw files (JSON, CSV, Parquet).
 - Azure SQL (fx-db) = Data Warehouse (or Operational Data Store): Strict rows and columns built for fast SQL querying and    dashboards.
- Serverless Compute: You didn't rent a virtual machine that runs 24/7. Azure Functions only spins up for a few seconds when the timer ticks or a file lands, and shuts down right after.
