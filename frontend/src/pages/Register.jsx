
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api/axios";

export default function Register() {
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
  });

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setLoading(true);

    try {
      await api.post("/auth/register", {
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
      });

      // Registration successful
      navigate("/login", {
        state: { message: "Registration successful! Please log in." },
      });
    } catch (err) {
      console.error("Registration error:", err.response?.data || err);

      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "Registration failed. Please try again."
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
        <h3 className="mb-4">Create account</h3>

        <input
          className="form-control mb-3"
          placeholder="Full name"
          required
          value={form.name}
          onChange={(e) =>
            setForm({ ...form, name: e.target.value })
          }
        />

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
          placeholder="Password (min 8 chars)"
          required
          minLength={8}
          value={form.password}
          onChange={(e) =>
            setForm({ ...form, password: e.target.value })
          }
        />

        {error && (
          <div className="text-danger small mb-3">
            {error}
          </div>
        )}

        <button
          type="submit"
          className="btn btn-nc w-100 mb-3"
          disabled={loading}
        >
          {loading ? "Creating account..." : "Register"}
        </button>

        <small>
          Already registered? <Link to="/login">Login</Link>
        </small>
      </form>
    </div>
  );
}
