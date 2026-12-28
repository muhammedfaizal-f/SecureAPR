
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api/axios";
import "../pages/Login.css";

export default function Login() {
  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError("");
    setLoading(true);

    try {
      const { data } = await api.post("/auth/login", {
        email: form.email.trim().toLowerCase(),
        password: form.password,
      });

      // Store the real JWT returned by FastAPI
      localStorage.setItem("token", data.access_token);

      // Store authenticated user information
      localStorage.setItem("user", JSON.stringify(data.user));

      navigate("/dashboard");
    } catch (err) {
      console.error("Login error:", err.response?.data || err);

      setError(
        err.response?.data?.detail || "Login failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container d-flex align-items-center justify-content-center min-vh-100">
      <form
        className="nc-card"
        style={{ width: 400 }}
        onSubmit={handleSubmit}
      >
        <h3 className="mb-1">
          Secure
          <span style={{ color: "var(--nc-primary)" }}>APR</span>
        </h3>

        <p className="text-muted-nc mb-4">
          Secure automated program repair
        </p>

        <input
          className="form-control mb-3"
          type="email"
          placeholder="Email"
          required
          value={form.email}
          onChange={(e) =>
            setForm({ ...form, email: e.target.value })
          }
        />

        <input
          className="form-control mb-3"
          type="password"
          placeholder="Password"
          required
          value={form.password}
          onChange={(e) =>
            setForm({ ...form, password: e.target.value })
          }
        />

        {error && (
          <div className="text-danger mb-3">
            {error}
          </div>
        )}

        <button
          type="submit"
          className="btn btn-nc w-100 mb-3"
          disabled={loading}
        >
          {loading ? "Logging in..." : "Login"}
        </button>

        <small>
          No account? <Link to="/register">Register</Link>
        </small>
      </form>
    </div>
  );
}
