# fx-pipeline

An event-driven, serverless Foreign Exchange (FX) data pipeline built on Microsoft Azure (Free Tier) in `southafricanorth`.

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
