# 🌱 FoodVerse AI

### Multimodal AI Food Intelligence Platform

FoodVerse AI is an AI-powered food intelligence platform designed to help users explore food, estimate nutritional information, assess visible food freshness, generate recipes and plan meals.

## 🚀 Features

### 1. Food Recognition
- Identify food from uploaded images.
- Estimate nutritional values.
- Display calories, protein, carbohydrates and fats.
- Generate an estimated health score.

### 2. Nutrition Analysis
- Estimated nutritional breakdown.
- Nutrition information visualization.
- Food-related insights.

### 3. Food Freshness Checker
- Visual food appearance analysis.
- Freshness classification.
- Visible signs and recommendations.

### 4. Smart Recipe Generator
- Generate recipes using available ingredients.
- Display cooking instructions.
- Show estimated nutrition and cooking time.

### 5. Restaurant Hygiene Monitoring
- Hygiene monitoring interface preview.
- Restaurant food-handling awareness.
- Video upload interface for future development.

### 6. 7-Day Meal Planner
- Weekly breakfast, lunch and dinner planning.
- Sample meal plans for users.

## 🛠️ Technologies Used

- React.js
- Vite
- Python
- FastAPI
- Google Gemini API
- HTML
- CSS
- JavaScript

## 📂 Project Structure

```text
FoodVerse-AI/
├── src/
│   ├── App.jsx
│   ├── App.css
│   └── main.jsx
├── foodverse-backend/
│   ├── main.py
│   ├── .env
│   └── venv/
├── package.json
└── README.md
```

## ⚙️ Installation

### Frontend

```bash
npm install
npm run dev
```

### Backend

Navigate to the backend directory.

Activate the Python environment and run:

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app --reload --port 8001
```

## 🔗 Local URLs

- Frontend: http://localhost:5173
- Backend: http://127.0.0.1:8001
- API Documentation: http://127.0.0.1:8001/docs
- Backend Health: http://127.0.0.1:8001/health

## 🔐 API Configuration

Create a `.env` file inside `foodverse-backend`.

Add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

Never publish your API key or `.env` file on GitHub.

## ⚠️ Limitations

- Nutrition values are estimates.
- Visual freshness assessment cannot guarantee food safety.
- Restaurant hygiene video monitoring is currently a demonstration interface.
- Demo results are not actual AI assessments.
- AI features depend on API availability and quota.

## 🎯 Future Scope

- Real-time restaurant hygiene detection.
- Video-based food handling analysis.
- Advanced nutrition tracking.
- Personalized meal recommendations.
- Mobile application integration.
- Food waste detection.
- User authentication and saved history.

## 👨‍💻 Project

**FoodVerse AI — Smart Food Intelligence Platform**

Built using React, FastAPI, Python and Gemini AI.