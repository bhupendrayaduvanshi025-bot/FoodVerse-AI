
import os
import json
import base64
import io
import tempfile
import hashlib
import hmac
import secrets
import time

import psycopg
from psycopg.rows import dict_row
from psycopg.errors import UniqueViolation

from dotenv import load_dotenv
from fastapi import (
    FastAPI, UploadFile, File, HTTPException, Form, Depends
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from google import genai
from groq import Groq
from PIL import Image, ImageOps

from hygiene_monitor import analyze_video

load_dotenv()

app = FastAPI(title="FoodVerse AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL = "gemini-3.8-flash"
GROQ_MODEL = "qwen/qwen3.8-27b"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(BASE_DIR, "generated_videos")
DATABASE_URL = os.getenv("DATABASE_URL")

os.makedirs(GENERATED_DIR, exist_ok=True)

app.mount(
    "/generated-videos",
    StaticFiles(directory=GENERATED_DIR),
    name="generated-videos"
)

SECRET_KEY = os.getenv("AUTH_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError("AUTH_SECRET_KEY is not configured.")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not configured.")

security = HTTPBearer(auto_error=False)


# NEON POSTGRESQL DATABASE

def get_db():
    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=15
    )


def initialize_database():
    connection = get_db()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.commit()
    finally:
        connection.close()


initialize_database()


# MODELS

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class MealPlanRequest(BaseModel):
    diet_preference: str
    goal: str
    budget: str


# PASSWORD SECURITY

def hash_password(password):
    salt = secrets.token_bytes(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        310000
    )

    return (
        base64.urlsafe_b64encode(salt).decode()
        + "."
        + base64.urlsafe_b64encode(hashed).decode()
    )


def verify_password(password, stored_hash):
    try:
        salt_text, hash_text = stored_hash.split(".")

        salt = base64.urlsafe_b64decode(salt_text)
        expected = base64.urlsafe_b64decode(hash_text)

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            310000
        )

        return hmac.compare_digest(actual, expected)

    except Exception:
        return False


# TOKEN SECURITY

def create_token(user_id):
    payload = {
        "user_id": user_id,
        "exp": int(time.time()) + 86400
    }

    encoded = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).decode().rstrip("=")

    signature = hmac.new(
        SECRET_KEY.encode(),
        encoded.encode(),
        hashlib.sha256
    ).digest()

    signed = base64.urlsafe_b64encode(
        signature
    ).decode().rstrip("=")

    return encoded + "." + signed


def verify_token(token):
    try:
        encoded, supplied_signature = token.split(".")

        expected_signature = hmac.new(
            SECRET_KEY.encode(),
            encoded.encode(),
            hashlib.sha256
        ).digest()

        expected = base64.urlsafe_b64encode(
            expected_signature
        ).decode().rstrip("=")

        if not hmac.compare_digest(supplied_signature, expected):
            raise ValueError("Invalid token")

        padded = encoded + "=" * (-len(encoded) % 4)

        payload = json.loads(
            base64.urlsafe_b64decode(padded)
        )

        if payload["exp"] < int(time.time()):
            raise ValueError("Token expired")

        return int(payload["user_id"])

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login token"
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Please log in first"
        )

    user_id = verify_token(credentials.credentials)
    connection = get_db()

    try:
        user = connection.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (user_id,)
        ).fetchone()
    finally:
        connection.close()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User account not found"
        )

    return dict(user)


# AUTHENTICATION

@app.post("/auth/register")
def register_user(data: RegisterRequest):
    name = data.name.strip()
    email = str(data.email).lower().strip()

    if not name:
        raise HTTPException(status_code=400, detail="Name is required")

    if len(name) > 100:
        raise HTTPException(status_code=400, detail="Name is too long")

    if len(data.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters"
        )

    if len(data.password) > 128:
        raise HTTPException(status_code=400, detail="Password is too long")

    connection = get_db()

    try:
        user = connection.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (name, email, hash_password(data.password))
        ).fetchone()

        connection.commit()
        user_id = user["id"]

        return {
            "message": "Registration successful",
            "user": {
                "id": user_id,
                "name": name,
                "email": email
            }
        }

    except UniqueViolation:
        connection.rollback()
        raise HTTPException(
            status_code=409,
            detail="This email is already registered"
        )

    finally:
        connection.close()


@app.post("/auth/login")
def login_user(data: LoginRequest):
    email = str(data.email).lower().strip()
    connection = get_db()

    try:
        user = connection.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        ).fetchone()
    finally:
        connection.close()

    if not user or not verify_password(
        data.password,
        user["password_hash"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    token = create_token(user["id"])

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    }


@app.get("/auth/me")
def current_user(user=Depends(get_current_user)):
    return {
        "logged_in": True,
        "user": user
    }


# IMAGE PREPARATION FOR GROQ

def prepare_groq_image(image_bytes):
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.load()
            image = ImageOps.exif_transpose(image)

            if image.mode in ("RGBA", "LA"):
                converted = image.convert("RGBA")
                background = Image.new(
                    "RGB", converted.size, (255, 255, 255)
                )
                background.paste(
                    converted,
                    mask=converted.getchannel("A")
                )
                image = background
            else:
                image = image.convert("RGB")

            image.thumbnail((1600, 1600))
            output = io.BytesIO()

            image.save(
                output,
                format="JPEG",
                quality=85,
                optimize=True
            )

            return output.getvalue()

    except Exception as error:
        raise ValueError(
            f"Could not convert uploaded image: {str(error)}"
        )


# AI PROVIDERS: GEMINI PRIMARY + GROQ BACKUP

def ask_ai(prompt, image_bytes=None, mime_type=None):
    errors = []

    try:
        gemini_key = os.getenv("GEMINI_API_KEY")

        if not gemini_key:
            raise Exception("GEMINI_API_KEY is missing")

        client = genai.Client(api_key=gemini_key)
        contents = [prompt]

        if image_bytes is not None:
            contents.append(
                genai.types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=mime_type or "image/jpeg"
                )
            )

        print(f"Trying Gemini model: {MODEL}")

        response = client.models.generate_content(
            model=MODEL,
            contents=contents
        )

        if not response.text:
            raise Exception("Gemini returned an empty response")

        print("AI Provider: Gemini")
        return response.text, "Gemini"

    except Exception as error:
        errors.append(f"Gemini: {type(error).__name__}: {error}")
        print("Gemini failed:", error)
        print("Trying Groq backup...")

    try:
        groq_key = os.getenv("GROQ_API_KEY")

        if not groq_key:
            raise Exception("GROQ_API_KEY is missing")

        client = Groq(api_key=groq_key)

        if image_bytes is not None:
            jpeg_bytes = prepare_groq_image(image_bytes)
            encoded_image = base64.b64encode(
                jpeg_bytes
            ).decode("utf-8")

            message_content = [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": (
                            f"data:image/jpeg;base64,"
                            f"{encoded_image}"
                        )
                    }
                }
            ]
        else:
            message_content = prompt

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "user", "content": message_content}
            ],
            temperature=0.2,
            max_completion_tokens=4096
        )

        result = response.choices[0].message.content

        if not result:
            raise Exception("Groq returned an empty response")

        print("AI Provider: Groq")
        return result, "Groq"

    except Exception as error:
        errors.append(f"Groq: {type(error).__name__}: {error}")
        print("Groq failed:", error)

    raise RuntimeError(
        "Both AI providers failed. " + " | ".join(errors)
    )


# JSON PARSER

def parse_json(text):
    text = text.strip()

    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()

    start = text.find("{")
    end = text.rfind("}")

    if start != -1 and end != -1:
        text = text[start:end + 1]

    return json.loads(text)


# LOCAL RECIPE DATABASE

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
        "calories": 220, "protein": 5, "carbs": 35, "fat": 7
    },
    {
        "keywords": ["rice", "chawal"],
        "name": "Simple Vegetable Rice",
        "ingredients": [
            "Rice", "Mixed vegetables", "Onion", "Salt", "Oil"
        ],
        "instructions": [
            "Wash the rice.",
            "Heat oil and cook onion.",
            "Add vegetables.",
            "Add rice, salt and water.",
            "Cook until rice is tender.",
            "Serve warm."
        ],
        "time": "25 minutes",
        "calories": 280, "protein": 7, "carbs": 48, "fat": 6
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
        "calories": 320, "protein": 18, "carbs": 12, "fat": 22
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
        "calories": 240, "protein": 14, "carbs": 8, "fat": 16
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
        "calories": 230, "protein": 13, "carbs": 32, "fat": 6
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
        "calories": 160, "protein": 4, "carbs": 20, "fat": 7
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


# HOME

@app.get("/")
def home():
    return {"message": "FoodVerse AI Backend is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/list-models")
def list_models():
    return {
        "primary": MODEL,
        "backup": GROQ_MODEL
    }


# FOOD RECOGNITION

@app.post("/analyze-food")
async def analyze_food(
    file: UploadFile = File(...),
    user=Depends(get_current_user)
):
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
        result, provider = ask_ai(
            prompt, image_bytes, file.content_type
        )

        data = parse_json(result)
        data["mode"] = "AI"
        data["provider"] = provider
        return data

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Food analysis failed: {str(error)}"
        )


# FRESHNESS CHECKER

@app.post("/check-freshness")
async def check_freshness(
    file: UploadFile = File(...),
    user=Depends(get_current_user)
):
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
        result, provider = ask_ai(
            prompt, image_bytes, file.content_type
        )

        data = parse_json(result)
        data["model_used"] = provider
        data["mode"] = "AI"
        data["provider"] = provider
        return data

    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Freshness analysis failed: {str(error)}"
        )


# RECIPE GENERATOR

@app.post("/generate-recipe")
async def generate_recipe(
    ingredients: str = Form(...),
    user=Depends(get_current_user)
):
    return local_recipe(ingredients)


# AI 7-DAY MEAL PLANNER

@app.post("/generate-meal-plan")
async def generate_meal_plan(
    request: MealPlanRequest,
    user=Depends(get_current_user)
):
    diet_options = ["vegetarian", "eggetarian", "nonvegetarian"]
    goal_options = ["weight-loss", "maintenance", "muscle"]
    budget_options = ["budget", "moderate", "flexible"]

    diet = request.diet_preference.lower().strip()
    goal = request.goal.lower().strip()
    budget = request.budget.lower().strip()

    if diet not in diet_options:
        raise HTTPException(status_code=400, detail="Invalid food preference")

    if goal not in goal_options:
        raise HTTPException(status_code=400, detail="Invalid meal goal")

    if budget not in budget_options:
        raise HTTPException(status_code=400, detail="Invalid food budget")

    diet_labels = {
        "vegetarian": "Strict vegetarian. Do not include meat, fish or eggs.",
        "eggetarian": "Eggetarian. Eggs and vegetarian foods are allowed, but no meat or fish.",
        "nonvegetarian": "Non-vegetarian. Eggs, meat, fish and vegetarian foods are allowed."
    }

    goal_labels = {
        "weight-loss": "Weight management with sensible portions and balanced meals.",
        "maintenance": "Balanced everyday nutrition and weight maintenance.",
        "muscle": "Muscle gain with protein-rich foods and adequate energy."
    }

    budget_labels = {
        "budget": "Use affordable Indian household ingredients and economical meals.",
        "moderate": "Use moderately priced ingredients with good variety.",
        "flexible": "Use flexible ingredients and a wider variety of meals."
    }

    prompt = f"""
You are FoodVerse AI, an Indian food and meal-planning assistant.

Create a practical, varied, seven-day Indian meal plan.

USER PREFERENCES:
Food preference: {diet_labels[diet]}
Goal: {goal_labels[goal]}
Budget: {budget_labels[budget]}

RULES:
1. Generate exactly seven days, Monday through Sunday.
2. Every day needs breakfast, lunch, dinner and snacks.
3. Use realistic Indian meals and commonly available ingredients.
4. Follow dietary preference strictly.
5. Avoid repeating exactly the same full meal every day.
6. Keep budget choices appropriate.
7. Include protein-rich options where suitable.
8. Provide estimated daily calories and protein in grams.
9. Do not claim nutrition values are exact.
10. Do not prescribe medical diets or guarantee weight changes.
11. Use reasonable, balanced portions.

RETURN ONLY VALID JSON.
No Markdown or code fences.

Use this exact structure:

{{
  "weekly_plan": [
    {{
      "day": "Monday",
      "breakfast": "Meal description",
      "lunch": "Meal description",
      "dinner": "Meal description",
      "snacks": "Snack description",
      "estimated_calories": 2000,
      "estimated_protein_g": 60,
      "note": "Short practical nutrition tip"
    }}
  ],
  "summary": "Short explanation of the meal plan",
  "shopping_tips": ["Tip one", "Tip two"]
}}

The weekly_plan array MUST contain exactly seven objects.
All nutrition figures are approximate estimates.
"""

    try:
        result, provider = ask_ai(prompt)
        data = parse_json(result)
        weekly_plan = data.get("weekly_plan")

        if not isinstance(weekly_plan, list) or len(weekly_plan) != 7:
            raise ValueError("AI did not return exactly seven days")

        required_fields = [
            "day", "breakfast", "lunch", "dinner",
            "snacks", "estimated_calories",
            "estimated_protein_g", "note"
        ]

        for day in weekly_plan:
            if not isinstance(day, dict):
                raise ValueError("Invalid meal plan day")

            for field in required_fields:
                if field not in day:
                    raise ValueError(f"Missing meal plan field: {field}")

        return {
            "weekly_plan": weekly_plan,
            "summary": data.get("summary", ""),
            "shopping_tips": data.get("shopping_tips", []),
            "diet_preference": diet,
            "goal": goal,
            "budget": budget,
            "provider": provider,
            "model_used": provider,
            "mode": "AI"
        }

    except Exception as error:
        print(f"Meal planner error: {str(error)}")
        raise HTTPException(
            status_code=503,
            detail=f"AI meal plan generation failed: {str(error)}"
        )


# RESTAURANT HYGIENE VIDEO ANALYSIS

@app.post("/analyze-hygiene-video")
async def analyze_hygiene_video(
    file: UploadFile = File(...),
    user=Depends(get_current_user)
):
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
                f"/generated-videos/{output_filename}"
            )

        return result

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
