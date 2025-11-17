from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import pandas as pd
import numpy as np
import os

app = FastAPI(title="Neighborhood Trend Index / Deal Score App")

# -----------------------
# Setup static files & templates
# -----------------------
app.mount("/static", StaticFiles(directory="."), name="static")
templates = Jinja2Templates(directory=".")

# -----------------------
# Load CSV with all data (dummy CSV with NTI, deal score, similar homes info)
# -----------------------
csv_path = os.path.join(".", "nti_demo_data.csv")
zhvi_df = pd.read_csv(csv_path, dtype=str)
zhvi_df["zip"] = zhvi_df["zip"].astype(str).str.strip()
zhvi_df["zhvi"] = pd.to_numeric(zhvi_df["zhvi"], errors='coerce').fillna(0)
zhvi_df["nti_score"] = pd.to_numeric(zhvi_df["nti_score"], errors='coerce').fillna(0)
zhvi_df["nti_bucket"] = zhvi_df["nti_bucket"].fillna("No data")
zhvi_df["bedrooms"] = zhvi_df.get("bedrooms", pd.Series([np.nan]*len(zhvi_df)))
zhvi_df["bathrooms"] = zhvi_df.get("bathrooms", pd.Series([np.nan]*len(zhvi_df)))
zhvi_df["sqft"] = zhvi_df.get("sqft", pd.Series([np.nan]*len(zhvi_df)))

# -----------------------
# Helper functions
# -----------------------
def compute_nti(zip_code: str):
    df = zhvi_df[zhvi_df["zip"] == zip_code]
    if df.empty:
        return {"nti_score": None, "nti_bucket": "No data"}
    nti_score = df.iloc[-1]["nti_score"]
    nti_bucket = df.iloc[-1]["nti_bucket"]
    return {"nti_score": round(float(nti_score), 2), "nti_bucket": nti_bucket}

def compute_deal_score(zip_code: str):
    df = zhvi_df[zhvi_df["zip"] == zip_code]
    if df.empty:
        return {"deal_score": None}
    # Using last NTI score as deal score (dummy)
    return {"deal_score": round(float(df.iloc[-1]["nti_score"] / 20), 2)}  # scale 1-5

def get_neighborhood_info(zip_code: str):
    df = zhvi_df[zhvi_df["zip"] == zip_code]
    if df.empty:
        return {"description": "No data available.", "similar_homes": []}

    # Neighborhood description
    row = df.iloc[-1]
    description_text = (
        f"Population: {row.get('Population','N/A')} | "
        f"Median Income: {row.get('Median_Income','N/A')} | "
        f"Crime Rate: {row.get('Crime_Rate','N/A')} | "
        f"Number of Schools: {row.get('Num_Schools','N/A')}"
    )

    # Similar Homes (top 5 by price diff)
    all_other = zhvi_df[zhvi_df["zip"] != zip_code].copy()
    all_other["zhvi"] = all_other["zhvi"].astype(float)
    region_price = float(row["zhvi"])
    all_other["price_diff"] = (all_other["zhvi"] - region_price).abs()
    top5 = all_other.sort_values("price_diff").head(5)
    similar_homes = []
    for _, r in top5.iterrows():
        similar_homes.append({
            "address": r.get("Address", r["zip"]),
            "deal_score": round(float(r.get("nti_score",0)/20),2),
            "bedrooms": r.get("bedrooms", "N/A"),
            "bathrooms": r.get("bathrooms", "N/A"),
            "sqft": r.get("sqft", "N/A")
        })

    return {"description": description_text, "similar_homes": similar_homes}

# -----------------------
# Routes
# -----------------------
@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/api/regions")
async def get_regions():
    regions = [{"id": str(r["zip"]),
                "name": f"{r['Address']} ({r.get('city','')}, {r.get('state_name','')}, ZIP: {r['zip']})"}
               for _, r in zhvi_df.drop_duplicates("zip").iterrows()]
    return JSONResponse(content={"regions": regions})

@app.get("/api/nti/{zip_code}")
async def get_nti(zip_code: str):
    return JSONResponse(content=compute_nti(zip_code))

@app.get("/api/deal-score/{zip_code}")
async def get_deal_score(zip_code: str):
    return JSONResponse(content=compute_deal_score(zip_code))

@app.get("/api/nti_trend/{zip_code}")
async def get_nti_trend(zip_code: str):
    df = zhvi_df[zhvi_df["zip"] == zip_code].copy()
    if df.empty:
        return {"trend": []}

    df['quarter'] = df['date']
    trend_records = [{"date": row["quarter"], "nti_score": round(float(row["nti_score"]),2),
                      "nti_bucket": row["nti_bucket"]} for _, row in df.iterrows()]
    return {"trend": trend_records}

@app.get("/api/neighborhood/{zip_code}")
async def region_info(zip_code: str):
    return JSONResponse(content=get_neighborhood_info(zip_code))
