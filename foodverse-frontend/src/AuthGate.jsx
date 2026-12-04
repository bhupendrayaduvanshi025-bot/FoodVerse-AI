
import { useEffect, useState } from "react";
import App from "./App";
import AuthPanel from "./AuthPanel";

const API = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8001"
).replace(/\/$/, "");

function AuthGate() {
  const [token, setToken] = useState(() => sessionStorage.getItem("foodverse_token"));
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    async function verifySession() {
      if (!token) {
        setChecking(false);
        return;
      }

      try {
        const response = await fetch(`${API}/auth/me`, {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (!response.ok) {
          sessionStorage.removeItem("foodverse_token");
          setToken(null);
          setUser(null);
        } else {
          const profile = await response.json();
          setUser(profile);
        }
      } catch {
        setUser(null);
      } finally {
        setChecking(false);
      }
    }

    verifySession();
  }, [token]);

  function handleAuthenticated(newToken, profile) {
    sessionStorage.setItem("foodverse_token", newToken);
    setToken(newToken);
    setUser(profile);
  }

  function handleLogout() {
    sessionStorage.removeItem("foodverse_token");
    setToken(null);
    setUser(null);
  }

  if (checking) {
    return (
      <div style={{ padding: "40px", textAlign: "center" }}>
        Checking your FoodVerse account...
      </div>
    );
  }

  if (!token || !user) {
    return <AuthPanel onAuthenticated={handleAuthenticated} />;
  }

  return (
    <>
      <div
        style={{
          padding: "10px 20px",
          background: "#e8f5ec",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
          flexWrap: "wrap",
        }}
      >
        <span>
          Logged in as <strong>{user.name || user.email || "User"}</strong>
        </span>
        <button onClick={handleLogout}>Logout</button>
      </div>

      <App />
    </>
  );
}

export default AuthGate;
