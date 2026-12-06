"""The public website. Run with:  python web_app.py"""
import threading
import webbrowser
from pathlib import Path

from setup_check import ensure

ensure(["fastapi", "uvicorn", "requests"], "requirements.txt")

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from converter import BadInput, ConverterError, CurrencyEngine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="RateShift", docs_url=None, redoc_url=None, openapi_url=None)
engine = CurrencyEngine()


@app.exception_handler(ConverterError)
def converter_error(_request, error):
    return JSONResponse({"error": str(error)},
                        status_code=400 if isinstance(error, BadInput) else 503)


@app.get("/api/currencies")
def currencies():
    return engine.currencies()


@app.get("/api/convert")
def convert(amount: str = Query(max_length=30),
            source: str = Query(alias="from", max_length=3),
            target: str = Query(alias="to", max_length=3)):
    return engine.convert(amount, source, target)


@app.get("/api/overview")
def overview(amount: str = Query(max_length=30),
             source: str = Query(alias="from", max_length=3)):
    """The same amount in a few popular currencies."""
    popular = ["GBP", "USD", "EUR", "INR", "JPY", "AUD", "CAD"]
    available = engine.latest()[0]
    codes = [c for c in popular if c in available and c != source.upper()][:6]
    return [engine.convert(amount, source, c) for c in codes]


@app.get("/api/history")
def history(source: str = Query(alias="from", max_length=3),
            target: str = Query(alias="to", max_length=3),
            period: str = Query("1M", alias="range", max_length=2)):
    return engine.history(source, target, period)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(STATIC / "favicon.ico")


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


if __name__ == "__main__":
    import uvicorn

    address = "http://127.0.0.1:8000"
    print(f"RateShift is running at {address}. Keep this window open. Ctrl+C stops it.")
    threading.Timer(1.5, webbrowser.open, [address]).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
