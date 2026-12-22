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
    
