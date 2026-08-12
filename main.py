import os
import uuid
import requests
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from transformers import pipeline
from gtts import gTTS

# Load environment variables
load_dotenv()

app = FastAPI(title="NEWSMATE API", version="2.0.0")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Constants
API_KEY = os.getenv("GNEWS_API_KEY")
BASE_URL = "https://gnews.io/api/v4"
AUDIO_DIR = "audio"

if not os.path.exists(AUDIO_DIR):
    os.makedirs(AUDIO_DIR, exist_ok=True)

app.mount("/audio", StaticFiles(directory=AUDIO_DIR), name="audio")

# Models
class NewsArticle(BaseModel):
    title: str
    description: str
    content: Optional[str]
    url: str
    image: Optional[str]
    publishedAt: str
    source: dict
    summary: Optional[str] = None

class NewsResponse(BaseModel):
    totalArticles: int
    articles: List[NewsArticle]

# NLP Models
print("Loading summarizer model...")
summarizer = pipeline("summarization", model="facebook/bart-large-cnn")

# Helper Functions
def summarize_text(text: str, max_length=120) -> str:
    if not text or len(text) < 50:
        return text
    try:
        summary = summarizer(text, max_length=max_length, min_length=40, do_sample=False)
        return summary[0]['summary_text']
    except Exception as e:
        print(f"Summarization error: {e}")
        return text

def generate_audio_file(text: str) -> str:
    filename = f"{uuid.uuid4()}.mp3"
    filepath = os.path.join(AUDIO_DIR, filename)
    try:
        tts = gTTS(text=text, lang='en')
        tts.save(filepath)
        return filename
    except Exception as e:
        print(f"TTS error: {e}")
        return ""

# Endpoints
@app.get("/")
async def root():
    return {"message": "NEWSMATE API is running", "version": "2.0.0"}

@app.get("/top-headlines", response_model=NewsResponse)
async def get_top_headlines(category: str = "general", lang: str = "en", country: str = "us", max: int = 10):
    url = f"{BASE_URL}/top-headlines?category={category}&lang={lang}&country={country}&max={max}&apikey={API_KEY}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        # Add summaries to the top few articles
        for i in range(min(3, len(data.get("articles", [])))):
            article = data["articles"][i]
            article["summary"] = summarize_text(article["description"] or article["title"])
            
        return data
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error fetching from GNews: {str(e)}")

@app.get("/search", response_model=NewsResponse)
async def search_news(q: str = Query(..., min_length=1), lang: str = "en", max: int = 10):
    url = f"{BASE_URL}/search?q={q}&lang={lang}&max={max}&apikey={API_KEY}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error fetching from GNews: {str(e)}")

@app.post("/generate-audio")
async def get_audio(text: str):
    if not text:
        raise HTTPException(status_code=400, detail="Text is required for TTS")
    
    filename = generate_audio_file(text)
    if filename:
        return {"audio_url": f"/audio/{filename}"}
    else:
        raise HTTPException(status_code=500, detail="Failed to generate audio")

@app.get("/digest")
async def get_daily_digest(category: str = "general"):
    url = f"{BASE_URL}/top-headlines?category={category}&lang=en&max=3&apikey={API_KEY}"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        articles = data.get("articles", [])
        digest = []
        for article in articles:
            summary = summarize_text(article["description"] or article["title"])
            digest.append({
                "title": article["title"],
                "summary": summary,
                "url": article["url"]
            })
            
        return {"category": category, "count": len(digest), "articles": digest}
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Error fetching from GNews: {str(e)}")

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong. Please try again later.", "error": str(exc)}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
