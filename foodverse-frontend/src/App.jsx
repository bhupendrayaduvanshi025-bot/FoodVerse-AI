
import { useEffect, useState } from "react";

const API = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8001"
).replace(/\/$/, "");

function authHeaders() {
  const token = sessionStorage.getItem("foodverse_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function readResponse(response, fallbackMessage) {
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail || fallbackMessage)
    );
  }

  return data;
}

function ProviderBadge({ result }) {
  if (!result) return null;

  const provider = result.provider || result.model_used || result.mode;
  if (!provider) return null;

  const value = String(provider).toLowerCase();
  const isGemini = value.includes("gemini");
  const isGroq = value.includes("groq");
  const isDemo = result.mode === "DEMO";

  const label = isDemo
    ? "DEMO MODE"
    : isGemini
      ? "GEMINI AI"
      : isGroq
        ? "GROQ AI (BACKUP)"
        : String(provider).toUpperCase();

  return (
    <p
      style={{
        display: "inline-block",
        padding: "8px 14px",
        borderRadius: "20px",
        background: isDemo ? "#fff3cd" : isGroq ? "#e0f2fe" : "#dcfce7",
        color: isDemo ? "#92400e" : isGroq ? "#075985" : "#166534",
        fontWeight: "bold",
        margin: "10px 0",
      }}
    >
      ⚡ AI Provider: {label}
    </p>
  );
}

function App() {
  const [backendStatus, setBackendStatus] = useState("Checking...");
  const [selectedImage, setSelectedImage] = useState(null);
  const [selectedVideo, setSelectedVideo] = useState(null);

  const [foodResult, setFoodResult] = useState(null);
  const [freshnessResult, setFreshnessResult] = useState(null);
  const [recipeResult, setRecipeResult] = useState(null);
  const [hygieneResult, setHygieneResult] = useState(null);

  const [ingredients, setIngredients] = useState("");
  const [loading, setLoading] = useState(false);
  const [hygieneLoading, setHygieneLoading] = useState(false);
  const [mealLoading, setMealLoading] = useState(false);

  const [message, setMessage] = useState("");
  const [hygieneMessage, setHygieneMessage] = useState("");
  const [mealMessage, setMealMessage] = useState("");

  const [dietPreference, setDietPreference] = useState("vegetarian");
  const [mealGoal, setMealGoal] = useState("maintenance");
  const [mealBudget, setMealBudget] = useState("budget");
  const [mealPlan, setMealPlan] = useState(null);
  const [mealPlanInfo, setMealPlanInfo] = useState(null);

  useEffect(() => {
    checkBackend();
  }, []);

  async function checkBackend() {
    try {
      const response = await fetch(`${API}/health`);
      setBackendStatus(response.ok ? "Connected" : "Disconnected");
    } catch {
      setBackendStatus("Disconnected");
    }
  }

  function handleImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    setSelectedImage(file);
    setFoodResult(null);
    setFreshnessResult(null);
    setMessage("");
  }

  function handleVideo(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    setSelectedVideo(file);
    setHygieneResult(null);
    setHygieneMessage("");
  }

  async function analyzeFood() {
    if (!selectedImage) {
      setMessage("Please select a food image first.");
      return;
    }

    setLoading(true);
    setMessage("");
    setFoodResult(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedImage);

      const response = await fetch(`${API}/analyze-food`, {
        method: "POST",
        headers: authHeaders(),
        body: formData,
      });

      setFoodResult(await readResponse(response, "Food analysis failed."));
    } catch (error) {
      setMessage(error.message || "Food analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  async function checkFreshness() {
    if (!selectedImage) {
      setMessage("Please select a food image first.");
      return;
    }

    setLoading(true);
    setMessage("");
    setFreshnessResult(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedImage);

      const response = await fetch(`${API}/check-freshness`, {
        method: "POST",
        headers: authHeaders(),
        body: formData,
      });

      setFreshnessResult(
        await readResponse(response, "Freshness analysis failed.")
      );
    } catch (error) {
      setMessage(error.message || "Freshness analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  async function generateRecipe() {
    if (!ingredients.trim()) {
      setMessage("Enter ingredients to generate a recipe.");
      return;
    }

    setLoading(true);
    setMessage("");
    setRecipeResult(null);

    try {
      const formData = new FormData();
      formData.append("ingredients", ingredients);

      const response = await fetch(`${API}/generate-recipe`, {
        method: "POST",
        headers: authHeaders(),
        body: formData,
      });

      setRecipeResult(
        await readResponse(response, "Recipe generation failed.")
      );
    } catch (error) {
      setMessage(error.message || "Recipe generation failed.");
    } finally {
      setLoading(false);
    }
  }

  async function analyzeHygieneVideo() {
    if (!selectedVideo) {
      setHygieneMessage("Please select a restaurant video first.");
      return;
    }

    setHygieneLoading(true);
    setHygieneMessage("");
    setHygieneResult(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedVideo);

      const response = await fetch(`${API}/analyze-hygiene-video`, {
        method: "POST",
        headers: authHeaders(),
        body: formData,
      });

      setHygieneResult(
        await readResponse(response, "Video analysis failed.")
      );
    } catch (error) {
      setHygieneMessage(error.message || "Video analysis failed.");
    } finally {
      setHygieneLoading(false);
    }
  }

  function extractMealPlan(data) {
    const candidates = [
      data?.days,
      data?.meal_plan?.days,
      data?.meal_plan,
      data?.plan?.days,
      data?.plan,
      data?.weekly_plan,
    ];

    const days = candidates.find(Array.isArray);

    if (!days || days.length !== 7) {
      throw new Error(
        "The AI response did not contain a complete 7-day meal plan. Please try again."
      );
    }

    return days;
  }

  async function generateMealPlan() {
    const token = sessionStorage.getItem("foodverse_token");

    if (!token) {
      setMealMessage("Please log in to generate your personalized meal plan.");
      setMealPlan(null);
      return;
    }

    setMealLoading(true);
    setMealMessage("");
    setMealPlan(null);
    setMealPlanInfo(null);

    try {
      const response = await fetch(`${API}/generate-meal-plan`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...authHeaders(),
        },
        body: JSON.stringify({
          diet_preference: dietPreference,
          goal: mealGoal,
          budget: mealBudget,
        }),
      });

      const data = await readResponse(
        response,
        "AI meal plan generation failed."
      );

      const days = extractMealPlan(data);

      setMealPlan(days);
      setMealPlanInfo(data);
    } catch (error) {
      setMealMessage(
        error.message || "Unable to generate the meal plan. Please try again."
      );
    } finally {
      setMealLoading(false);
    }
  }

  function scrollToSection(id) {
    document.getElementById(id)?.scrollIntoView({
      behavior: "smooth",
    });
  }

  function displayValue(value) {
    if (value === null || value === undefined || value === "") {
      return "Not provided";
    }

    if (Array.isArray(value)) {
      return value.join(", ");
    }

    if (typeof value === "object") {
      return JSON.stringify(value);
    }

    return value;
  }

  return (
    <div className="app-container">
      <aside className="sidebar">
        <h2>🥗 FoodVerse AI</h2>

        <button onClick={() => scrollToSection("home")}>🏠 Dashboard</button>
        <button onClick={() => scrollToSection("food")}>🍎 Food Recognition</button>
        <button onClick={() => scrollToSection("freshness")}>🔍 Freshness Checker</button>
        <button onClick={() => scrollToSection("recipe")}>👨‍🍳 Smart Recipe Generator</button>
        <button onClick={() => scrollToSection("hygiene")}>🏪 Restaurant Hygiene</button>
        <button onClick={() => scrollToSection("planner")}>📅 7-Day Meal Planner</button>

        <div style={{ marginTop: "auto", padding: "10px" }}>
          <p style={{ color: "#d5e9dc" }}>Backend</p>
          <p
            style={{
              color: backendStatus === "Connected" ? "#8ef0a7" : "#ffb4b4",
            }}
          >
            ● {backendStatus}
          </p>
          <button onClick={checkBackend}>Refresh Status</button>
        </div>
      </aside>

      <main className="main-content">
        <section className="hero section-anchor" id="home">
          <h1>Welcome to FoodVerse AI 🌱</h1>
          <p>
            Your AI-powered food intelligence platform for food recognition,
            estimated nutrition, visual freshness assessment, recipe creation,
            restaurant hygiene awareness and meal planning.
          </p>
          <p><strong>Smart food decisions, powered by technology.</strong></p>
          <p><strong>Gemini + Groq Automatic AI Backup System</strong></p>
        </section>

        <div className="dashboard-grid">
          <div className="card">
            <h3>🍎 Food Recognition</h3>
            <p>Identify food and estimate its nutrition.</p>
            <button onClick={() => scrollToSection("food")}>Explore</button>
          </div>

          <div className="card">
            <h3>🔍 Freshness Checker</h3>
            <p>Examine visible food appearance.</p>
            <button onClick={() => scrollToSection("freshness")}>Explore</button>
          </div>

          <div className="card">
            <h3>👨‍🍳 Smart Recipes</h3>
            <p>Generate recipes from ingredients.</p>
            <button onClick={() => scrollToSection("recipe")}>Explore</button>
          </div>

          <div className="card">
            <h3>📅 Meal Planner</h3>
            <p>Generate an AI-powered weekly meal plan.</p>
            <button onClick={() => scrollToSection("planner")}>Explore</button>
          </div>
        </div>

        {message && (
          <div className="card" style={{ borderLeft: "4px solid #e09a45" }}>
            <p>{message}</p>
          </div>
        )}

        <section className="card section-anchor" id="food">
          <h2>🍎 Food Recognition & Nutrition</h2>
          <p>Upload an image to identify food and estimate nutrition.</p>

          <input type="file" accept="image/*" onChange={handleImage} />

          {selectedImage && (
            <div className="image-preview">
              <img
                src={URL.createObjectURL(selectedImage)}
                alt="Selected food"
                style={{
                  maxWidth: "100%",
                  maxHeight: "300px",
                  borderRadius: "12px",
                }}
              />
            </div>
          )}

          <button disabled={loading} onClick={analyzeFood}>
            {loading ? "Analyzing..." : "Analyze Food"}
          </button>

          {foodResult && (
            <div className="card recipe-result">
              <h3>{foodResult.food_name}</h3>
              <ProviderBadge result={foodResult} />

              {foodResult.mode === "DEMO" && (
                <p><strong>⚠️ DEMO MODE — These are sample values, not image analysis.</strong></p>
              )}

              <div className="dashboard-grid">
                <div><h3>🔥 Calories</h3><p>{foodResult.calories} kcal</p></div>
                <div><h3>💪 Protein</h3><p>{foodResult.protein} g</p></div>
                <div><h3>🍚 Carbs</h3><p>{foodResult.carbs} g</p></div>
                <div><h3>🥑 Fat</h3><p>{foodResult.fat} g</p></div>
              </div>

              <h3>Health Score</h3>
              <p>{foodResult.health_score}/100</p>
              <h4>Description</h4>
              <p>{foodResult.description}</p>
              <h4>Ingredients</h4>
              <ul>
                {(foodResult.ingredients || []).map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
              <small>Nutrition estimates may vary based on portion size and ingredients.</small>
            </div>
          )}
        </section>

        <section className="card section-anchor" id="freshness">
          <h2>🔍 Food Freshness Checker</h2>
          <p>Assess visible appearance of food using an uploaded image.</p>
          <p><strong>Use the same uploaded image above.</strong></p>

          <button disabled={loading} onClick={checkFreshness}>
            {loading ? "Checking..." : "Check Freshness"}
          </button>

          {freshnessResult && (
            <div className="card recipe-result">
              <h3>{freshnessResult.freshness_status}</h3>
              <ProviderBadge result={freshnessResult} />

              {freshnessResult.mode === "DEMO" && (
                <p><strong>⚠️ DEMO MODE — No actual image freshness assessment was performed.</strong></p>
              )}

              <p><strong>Confidence:</strong> {freshnessResult.confidence}%</p>
              <h4>Visible Signs</h4>
              <ul>
                {(freshnessResult.visible_signs || []).map((sign, index) => (
                  <li key={index}>{sign}</li>
                ))}
              </ul>
              <h4>Description</h4>
              <p>{freshnessResult.description}</p>
              <h4>Recommendation</h4>
              <p>{freshnessResult.recommendation}</p>
              <small>Visual inspection cannot reliably confirm that food is safe to eat.</small>
            </div>
          )}
        </section>

        <section className="card section-anchor" id="recipe">
          <h2>👨‍🍳 Smart Recipe Generator</h2>
          <p>Enter available ingredients to create a recipe.</p>

          <label>Available ingredients</label>
          <input
            type="text"
            placeholder="e.g. potato, tomato, onion, rice"
            value={ingredients}
            onChange={(e) => setIngredients(e.target.value)}
          />

          <button disabled={loading} onClick={generateRecipe}>
            {loading ? "Generating..." : "Generate Recipe"}
          </button>

          {recipeResult && (
            <div className="card recipe-result">
              <h3>{recipeResult.recipe_name}</h3>
              <ProviderBadge result={recipeResult} />
              <p>{recipeResult.description}</p>
              <p><strong>Cooking Time:</strong> {recipeResult.cooking_time}</p>

              <div className="dashboard-grid">
                <div><h3>Calories</h3><p>{recipeResult.calories} kcal</p></div>
                <div><h3>Protein</h3><p>{recipeResult.protein} g</p></div>
                <div><h3>Carbs</h3><p>{recipeResult.carbs} g</p></div>
                <div><h3>Fat</h3><p>{recipeResult.fat} g</p></div>
              </div>

              <h4>Ingredients</h4>
              <ul>
                {(recipeResult.ingredients || []).map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>

              <h4>Instructions</h4>
              <ol>
                {(recipeResult.instructions || []).map((step, index) => (
                  <li key={index}>{step}</li>
                ))}
              </ol>
            </div>
          )}
        </section>

        <section className="card section-anchor" id="hygiene">
          <h2>🏪 Restaurant Hygiene Monitoring</h2>
          <p>
            Upload a restaurant video for experimental person detection
            and basic video analysis using OpenCV.
          </p>

          <div className="card">
            <h3>Video Analysis</h3>
            <p>
              This module checks video properties and uses NanoDet ONNX
              to detect people in sampled frames.
            </p>

            <label>Select restaurant video</label>
            <input
              type="file"
              accept=".mp4,.avi,.mov,.mkv,video/*"
              onChange={handleVideo}
            />

            {selectedVideo && (
              <p><strong>Selected file:</strong> {selectedVideo.name}</p>
            )}

            <button disabled={hygieneLoading} onClick={analyzeHygieneVideo}>
              {hygieneLoading ? "Analyzing Video..." : "Analyze Restaurant Video"}
            </button>

            {hygieneMessage && (
              <p style={{ color: "#d97706" }}>{hygieneMessage}</p>
            )}

            {hygieneResult && (
              <div className="card recipe-result">
                <h3>Video Analysis Complete</h3>

                <div className="dashboard-grid">
                  <div><h3>⏱️ Duration</h3><p>{hygieneResult.video_duration_seconds ?? "N/A"} seconds</p></div>
                  <div><h3>🎞️ Total Frames</h3><p>{hygieneResult.total_frames ?? "N/A"}</p></div>
                  <div><h3>🔍 Frames Checked</h3><p>{hygieneResult.frames_checked ?? "N/A"}</p></div>
                  <div><h3>💡 Brightness</h3><p>{hygieneResult.average_brightness ?? "N/A"}</p></div>
                  <div><h3>👤 Person Detections</h3><p>{hygieneResult.person_detections ?? "N/A"}</p></div>
                  <div><h3>🎥 Frames With People</h3><p>{hygieneResult.frames_with_people ?? "N/A"}</p></div>
                </div>

                <h4>Analysis Type</h4>
                <p>{hygieneResult.analysis_type || "Video analysis"}</p>
                <h4>Hygiene Status</h4>
                <p>{hygieneResult.hygiene_status || "Not assessed"}</p>
                <p>{hygieneResult.message || "Video processing completed."}</p>

                <p>
                  <strong>Important limitation:</strong> Person detection is
                  experimental. It does not detect gloves, hair caps,
                  handwashing, cleanliness or actual hygiene practices.
                </p>
                <small>This result is not a real food-safety or hygiene certification.</small>
              </div>
            )}
          </div>
        </section>

        <section className="card section-anchor" id="planner">
          <h2>📅 AI-Powered Personalized 7-Day Meal Planner</h2>
          <p>
            Generate a weekly meal plan using your food preference,
            personal goal and food budget.
          </p>

          <div className="card">
            <label htmlFor="dietPreference"><strong>Food Preference</strong></label>
            <select
              id="dietPreference"
              value={dietPreference}
              onChange={(e) => setDietPreference(e.target.value)}
              style={{
                display: "block",
                width: "100%",
                padding: "12px",
                margin: "8px 0 18px",
              }}
            >
              <option value="vegetarian">Vegetarian</option>
              <option value="eggetarian">Eggetarian</option>
              <option value="nonvegetarian">Non-vegetarian</option>
            </select>

            <label htmlFor="mealGoal"><strong>Your Goal</strong></label>
            <select
              id="mealGoal"
              value={mealGoal}
              onChange={(e) => setMealGoal(e.target.value)}
              style={{
                display: "block",
                width: "100%",
                padding: "12px",
                margin: "8px 0 18px",
              }}
            >
              <option value="weight-loss">Weight Loss</option>
              <option value="maintenance">Maintain Weight</option>
              <option value="muscle">Muscle Gain</option>
            </select>

            <label htmlFor="mealBudget"><strong>Food Budget</strong></label>
            <select
              id="mealBudget"
              value={mealBudget}
              onChange={(e) => setMealBudget(e.target.value)}
              style={{
                display: "block",
                width: "100%",
                padding: "12px",
                margin: "8px 0 18px",
              }}
            >
              <option value="budget">Budget Friendly</option>
              <option value="moderate">Moderate</option>
              <option value="flexible">Flexible</option>
            </select>

            <button
              disabled={mealLoading}
              onClick={generateMealPlan}
            >
              {mealLoading ? "Generating AI Meal Plan..." : "Generate My 7-Day AI Meal Plan"}
            </button>

            {mealLoading && (
              <p>Please wait while Gemini or Groq prepares your weekly plan.</p>
            )}
          </div>

          {mealMessage && (
            <div
              className="card"
              style={{ borderLeft: "4px solid #e09a45" }}
            >
              <p>{mealMessage}</p>
            </div>
          )}

          {mealPlan && (
            <div className="card recipe-result">
              <h3>Your AI-Generated Weekly Meal Plan</h3>
              <ProviderBadge result={mealPlanInfo} />

              <p>
                <strong>Preference:</strong> {dietPreference}
                {" | "}
                <strong>Goal:</strong> {mealGoal.replace("-", " ")}
              </p>
              <p><strong>Budget:</strong> {mealBudget}</p>

              {mealPlanInfo?.summary && (
                <p>{mealPlanInfo.summary}</p>
              )}

              {mealPlan.map((meal, index) => (
                <div className="card" key={meal.day || index}>
                  <h3>📅 {meal.day || `Day ${index + 1}`}</h3>

                  <p><strong>🌅 Breakfast:</strong> {displayValue(meal.breakfast)}</p>
                  <p><strong>☀️ Lunch:</strong> {displayValue(meal.lunch)}</p>
                  <p><strong>🌙 Dinner:</strong> {displayValue(meal.dinner)}</p>
                  <p><strong>🍎 Snacks:</strong> {displayValue(meal.snacks)}</p>

                  <div className="dashboard-grid">
                    <div>
                      <h4>🔥 Estimated Calories</h4>
                      <p>{displayValue(meal.estimated_calories)}</p>
                    </div>
                    <div>
                      <h4>💪 Estimated Protein</h4>
                      <p>
                        {meal.estimated_protein_g !== undefined
                          ? `${meal.estimated_protein_g} g`
                          : "Not provided"}
                      </p>
                    </div>
                  </div>

                  {meal.note && <p><strong>Note:</strong> {meal.note}</p>}
                </div>
              ))}

              {mealPlanInfo?.shopping_tips && (
                <div className="card">
                  <h3>🛒 Shopping Tips</h3>
                  {Array.isArray(mealPlanInfo.shopping_tips) ? (
                    <ul>
                      {mealPlanInfo.shopping_tips.map((tip, index) => (
                        <li key={index}>{tip}</li>
                      ))}
                    </ul>
                  ) : (
                    <p>{displayValue(mealPlanInfo.shopping_tips)}</p>
                  )}
                </div>
              )}

              <p>
                <strong>Nutrition note:</strong> Calorie and protein values
                are AI-generated estimates, not laboratory measurements.
                Adjust portions to your needs. This is general food guidance,
                not a medically prescribed diet.
              </p>
            </div>
          )}
        </section>

        <footer className="footer">
          <h3>FoodVerse AI 🌱</h3>
          <p>Smart Food Intelligence Platform</p>
          <p>Built with React, FastAPI, OpenCV, Gemini AI and Groq AI</p>
        </footer>
      </main>
    </div>
  );
}

export default App;
