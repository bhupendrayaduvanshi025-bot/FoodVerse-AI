import os
import json
import tempfile

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google import genai

from hygiene_monitor import analyze_video

load_dotenv()

app = FastAPI(title="FoodVerse AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL = "gemini-3.8-flash"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(BASE_DIR, "generated_videos")

os.makedirs(GENERATED_DIR, exist_ok=True)

app.mount(
    "/generated-videos",
    StaticFiles(directory=GENERATED_DIR),
    name="generated-videos"
)


def get_client():
    key = os.getenv("GEMINI_API_KEY")

    if not key:
        raise Exception("GEMINI_API_KEY missing in .env")

    return genai.Client(api_key=key)


def ask_ai(prompt, image_bytes=None, mime_type=None):
    client = get_client()
    contents = [prompt]

    if image_bytes is not None:
        contents.append(
            genai.types.Part.from_bytes(
                data=image_bytes,
                mime_type=mime_type or "image/jpeg"
            )
        )

    response = client.models.generate_content(
        model=MODEL,
        contents=contents
    )

    return response.text


def parse_json(text):
    text = text.strip()

    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()

    return json.loads(text)


def is_quota_error(error):
    msg = str(error).lower()

    return (
        "429" in msg
        or "quota" in msg
        or "resource_exhausted" in msg
        or "rate limit" in msg
    )


def demo_food():
    return {
        "food_name": "Demo Food Analysis",
        "calories": 250,
        "protein": 8,
        "carbs": 35,
        "fat": 9,
        "health_score": 75,
        "description": "Sample nutrition values only.",
        "ingredients": ["Demo ingredient"],
        "mode": "DEMO"
    }


def demo_freshness():
    return {
        "freshness_status": "Demo Result",
        "confidence": 0,
        "visible_signs": ["Image assessment not performed"],
        "recommendation": "Do not rely on this demo to determine food safety.",
        "description": "Sample result only.",
        "model_used": "Demo Mode",
        "mode": "DEMO"
    }


RECIPES = [
    {
        "keywords": ["potato", "aloo"],
        "name": "Simple Potato Curry",
        "ingredients": [
            "2 potatoes", "1 onion", "1 tomato",
            "Turmeric", "Cumin", "Salt", "Oil", "Water"
        ],
        "instructions": [
            "Wash, peel and chop potatoes.",
            "Heat oil and add cumin.",
            "Add onion and cook until soft.",
            "Add tomato, turmeric and salt.",
            "Add potatoes and mix.",
            "Add water, cover and cook until soft.",
            "Serve hot."
        ],
        "time": "25 minutes",
        "calories": 220,
        "protein": 5,
        "carbs": 35,
        "fat": 7
    },
    {
        "keywords": ["rice", "chawal"],
        "name": "Simple Vegetable Rice",
        "ingredients": ["Rice", "Mixed vegetables", "Onion", "Salt", "Oil"],
        "instructions": [
            "Wash the rice.",
            "Heat oil and cook onion.",
            "Add vegetables.",
            "Add rice, salt and water.",
            "Cook until rice is tender.",
            "Serve warm."
        ],
        "time": "25 minutes",
        "calories": 280,
        "protein": 7,
        "carbs": 48,
        "fat": 6
    },
    {
        "keywords": ["paneer"],
        "name": "Easy Paneer Curry",
        "ingredients": ["Paneer", "Onion", "Tomato", "Spices", "Oil"],
        "instructions": [
            "Cut paneer into cubes.",
            "Cook chopped onion in oil.",
            "Add tomato and spices.",
            "Add paneer and a little water.",
            "Cook gently and serve."
        ],
        "time": "20 minutes",
        "calories": 320,
        "protein": 18,
        "carbs": 12,
        "fat": 22
    },
    {
        "keywords": ["egg", "eggs"],
        "name": "Simple Egg Bhurji",
        "ingredients": ["2 eggs", "Onion", "Tomato", "Salt", "Oil"],
        "instructions": [
            "Chop onion and tomato.",
            "Heat oil and cook onion.",
            "Add tomato and seasoning.",
            "Add beaten eggs.",
            "Cook thoroughly until eggs are fully set.",
            "Serve hot."
        ],
        "time": "15 minutes",
        "calories": 240,
        "protein": 14,
        "carbs": 8,
        "fat": 16
    },
    {
        "keywords": ["dal", "lentil"],
        "name": "Simple Dal",
        "ingredients": ["Lentils", "Turmeric", "Salt", "Water", "Cumin"],
        "instructions": [
            "Wash lentils.",
            "Cook with water and turmeric until soft.",
            "Heat oil and add cumin.",
            "Add seasoning to cooked lentils.",
            "Simmer and serve."
        ],
        "time": "30 minutes",
        "calories": 230,
        "protein": 13,
        "carbs": 32,
        "fat": 6
    },
    {
        "keywords": ["tomato"],
        "name": "Tomato Vegetable Curry",
        "ingredients": ["Tomatoes", "Onion", "Spices", "Salt", "Oil"],
        "instructions": [
            "Chop tomatoes and onion.",
            "Heat oil and cook onion.",
            "Add tomatoes and spices.",
            "Cook until tomatoes soften.",
            "Simmer and serve."
        ],
        "time": "20 minutes",
        "calories": 160,
        "protein": 4,
        "carbs": 20,
        "fat": 7
    }
]


def local_recipe(ingredients_text):
    text = ingredients_text.lower()

    best_recipe = None
    best_score = 0

    for recipe in RECIPES:
        score = sum(
            1 for keyword in recipe["keywords"]
            if keyword in text
        )

        if score > best_score:
            best_score = score
            best_recipe = recipe

    if best_recipe:
        return {
            "recipe_name": best_recipe["name"],
            "ingredients": best_recipe["ingredients"],
            "instructions": best_recipe["instructions"],
            "cooking_time": best_recipe["time"],
            "calories": best_recipe["calories"],
            "protein": best_recipe["protein"],
            "carbs": best_recipe["carbs"],
            "fat": best_recipe["fat"],
            "description": "Local recipe. Nutrition values are estimates.",
            "model_used": "Local Recipe Engine",
            "mode": "LOCAL"
        }

    return {
        "recipe_name": "Simple Mixed Vegetable Recipe",
        "ingredients": [
            item.strip()
            for item in ingredients_text.split(",")
            if item.strip()
        ],
        "instructions": [
            "Wash and prepare ingredients.",
            "Heat oil in a pan.",
            "Add ingredients and suitable spices.",
            "Cook thoroughly.",
            "Serve warm."
        ],
        "cooking_time": "20 minutes",
        "calories": 250,
        "protein": 8,
        "carbs": 35,
        "fat": 9,
        "description": "Locally generated sample recipe.",
        "model_used": "Local Recipe Engine",
        "mode": "LOCAL"
    }


@app.get("/")
def home():
    return {"message": "FoodVerse AI Backend is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/list-models")
def list_models():
    return {"model": MODEL}


@app.post("/analyze-food")
async def analyze_food(file: UploadFile = File(...)):
    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image")

    prompt = """
    Analyze the food image.
    Return ONLY valid JSON with:
    food_name, calories, protein, carbs, fat,
    health_score, description, ingredients.
    Nutrition values must be estimates.
    """

    try:
        result = ask_ai(prompt, image_bytes, file.content_type)
        data = parse_json(result)
        data["mode"] = "AI"
        return data

    except Exception as e:
        if is_quota_error(e):
            return demo_food()

        raise HTTPException(status_code=500, detail=str(e))


@app.post("/check-freshness")
async def check_freshness(file: UploadFile = File(...)):
    image_bytes = await file.read()

    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image")

    prompt = """
    Examine visible food appearance.
    Return ONLY valid JSON with:
    freshness_status, confidence, visible_signs,
    recommendation, description, model_used.
    Use Fresh, Moderately Fresh, or Spoiled.
    Image assessment cannot confirm food safety.
    """

    try:
        result = ask_ai(prompt, image_bytes, file.content_type)
        data = parse_json(result)
        data["model_used"] = MODEL
        data["mode"] = "AI"
        return data

    except Exception as e:
        if is_quota_error(e):
            return demo_freshness()

        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate-recipe")
async def generate_recipe(ingredients: str = Form(...)):
    return local_recipe(ingredients)


@app.post("/analyze-hygiene-video")
async def analyze_hygiene_video(file: UploadFile = File(...)):
    extension = os.path.splitext(file.filename or "")[1].lower()

    if extension not in [".mp4", ".avi", ".mov", ".mkv"]:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format"
        )

    temp_path = None

    try:
        video_bytes = await file.read()

        if not video_bytes:
            raise HTTPException(status_code=400, detail="Empty video")

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=extension
        ) as temp_file:
            temp_file.write(video_bytes)
            temp_path = temp_file.name

        result = analyze_video(temp_path)

        result["filename"] = file.filename
        result["mode"] = "BASIC_VIDEO_ANALYSIS"

        output_filename = result.get("annotated_video_filename")

        if output_filename:
            result["annotated_video_url"] = (
                f"http://127.0.0.1:8001/generated-videos/{output_filename}"
            )

        return result

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)