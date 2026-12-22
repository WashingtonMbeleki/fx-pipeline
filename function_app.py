import azure.functions as func
import json
import logging
import os
import urllib.request
import pyodbc

app = func.FunctionApp()

# ROBOT 1: Wakes up daily at 08:00 SAST (06:00 UTC) and saves raw JSON to raw-rates
@app.timer_trigger(schedule="0 0 6 * * *", arg_name="mytimer", run_on_startup=False)
@app.blob_output(arg_name="outputblob", path="raw-rates/{datetime:yyyy-MM-dd}_rates.json", connection="AzureWebJobsStorage")
def fetch_fx_rates(mytimer: func.TimerRequest, outputblob: func.Out[str]) -> None:
    url = "https://api.frankfurter.dev/v2/rates?base=USD&quotes=ZAR,EUR,GBP"
    
    with urllib.request.urlopen(url) as response:
        raw_data = response.read().decode("utf-8")
    
    outputblob.set(raw_data)
    logging.info("Successfully fetched FX rates and saved to raw-rates container.")


# ROBOT 2: Wakes up automatically when a JSON lands in raw-rates, loads rows into fx-db
@app.blob_trigger(arg_name="myblob", path="raw-rates/{name}.json", connection="AzureWebJobsStorage")
def process_fx_rates(myblob: func.InputStream) -> None:
    logging.info(f"Processing new blob: {myblob.name}")
    
    raw_text = myblob.read().decode("utf-8")
    data = json.loads(raw_text)
    
    conn_str = os.environ["SQL_CONNECTION_STRING"]
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    
    rates_list = data if isinstance(data, list) else data.get("rates", [])
    
    for item in rates_list:
        rate_date = item.get("date")
        base_curr = item.get("base", "USD")
        quote_curr = item.get("quote")
        rate_val = item.get("rate")
        
        if rate_date and quote_curr and rate_val is not None:
            cursor.execute("""
                IF NOT EXISTS (
                    SELECT 1 FROM daily_rates
                    WHERE rate_date = ? AND base_currency = ? AND quote_currency = ?
                )
                INSERT INTO daily_rates (rate_date, base_currency, quote_currency, rate)
                VALUES (?, ?, ?, ?)
            """, rate_date, base_curr, quote_curr, rate_date, base_curr, quote_curr, rate_val)
            
    conn.commit()
    cursor.close()
    conn.close()
    logging.info("Successfully loaded cleaned FX rates into fx-db.")
