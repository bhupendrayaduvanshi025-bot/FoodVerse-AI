
import { useState } from "react";

const API = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8001"
).replace(/\/$/, "");

function AuthPanel({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setLoading(true);
    setMessage("");

    try {
      const endpoint =
        mode === "register" ? "/auth/register" : "/auth/login";

      const body =
        mode === "register"
          ? { name: name.trim(), email: email.trim(), password }
          : { email: email.trim(), password };

      const response = await fetch(`${API}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || "Authentication failed")
        );
      }

      if (mode === "register") {
        setMessage("Account created successfully! Please log in.");
        setMode("login");
        setPassword("");
        return;
      }

      const token = data.access_token;

      if (!token) {
        throw new Error("Login succeeded but no access token was returned.");
      }

      const profileResponse = await fetch(`${API}/auth/me`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const profile = await profileResponse.json();

      if (!profileResponse.ok) {
        throw new Error("Could not load your account profile.");
      }

      onAuthenticated(token, profile);
    } catch (error) {
      setMessage(error.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  const inputStyle = {
    width: "100%",
    padding: "12px",
    margin: "8px 0 14px",
    border: "1px solid #cbd5e1",
    borderRadius: "8px",
    boxSizing: "border-box",
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "20px",
        background: "#f0f7f2",
      }}
    >
      <div
        className="card"
        style={{ width: "100%", maxWidth: "420px", padding: "30px" }}
      >
        <h1 style={{ textAlign: "center" }}>🥗 FoodVerse AI</h1>
        <h2 style={{ textAlign: "center" }}>
          {mode === "login" ? "Welcome Back" : "Create Your Account"}
        </h2>

        <p style={{ textAlign: "center" }}>
          {mode === "login"
            ? "Log in to continue to FoodVerse AI."
            : "Register to get started."}
        </p>

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <>
              <label>Full Name</label>
              <input
                style={inputStyle}
                type="text"
                placeholder="Enter your name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                required
              />
            </>
          )}

          <label>Email Address</label>
          <input
            style={inputStyle}
            type="email"
            placeholder="Enter your email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />

          <label>Password</label>
          <input
            style={inputStyle}
            type="password"
            placeholder="Enter your password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            minLength={8}
            required
          />

          <button
            type="submit"
            disabled={loading}
            style={{ width: "100%", padding: "12px", marginTop: "8px" }}
          >
            {loading
              ? "Please wait..."
              : mode === "login"
                ? "Login"
                : "Create Account"}
          </button>
        </form>

        {message && (
          <p style={{ marginTop: "16px", overflowWrap: "anywhere" }}>
            {message}
          </p>
        )}

        <p style={{ textAlign: "center", marginTop: "20px" }}>
          {mode === "login"
            ? "Don't have an account?"
            : "Already have an account?"}
        </p>

        <button
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "register" : "login");
            setMessage("");
          }}
          style={{ width: "100%" }}
        >
          {mode === "login" ? "Register Here" : "Login Here"}
        </button>
      </div>
    </div>
  );
}

export default AuthPanel;
