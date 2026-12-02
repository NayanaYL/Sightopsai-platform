
import { useState } from 'react';
import type { FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';

import {
  ScanLine,
  ShieldCheck,
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowRight,
  Camera,
  BrainCircuit,
  CheckCircle2
} from 'lucide-react';

import api from '../../services/api';

export default function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleLogin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const response = await api.post('/auth/login', {
        email,
        password
      });

      sessionStorage.setItem(
        'access_token',
        response.data.access_token
      );

      navigate('/', { replace: true });

    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        setError(
          err.response?.status === 401
            ? 'Invalid email or password.'
            : 'Login failed. Check the backend connection.'
        );
      } else {
        setError('An unexpected error occurred.');
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">

      <section className="login-brand-section">

        <div className="login-logo">
          <ScanLine size={46} color="#3b82f6" />
          <h1>SightOps<span>AI</span></h1>
        </div>

        <p className="login-subtitle">
          INDUSTRIAL VISION INSPECTION PLATFORM
        </p>

        <div className="login-visual">
          <ScanLine size={120} color="#3b82f6" />
        </div>

        <h2>
          Intelligent Inspection.
          <br />
          Industrial Precision.
        </h2>

        <p className="login-description">
          AI-powered quality control and automated
          visual inspection for modern industries.
        </p>

        <div className="login-features">
          <span><Camera size={18} /> Machine Vision</span>
          <span><BrainCircuit size={18} /> AI Detection</span>
          <span><CheckCircle2 size={18} /> Quality Control</span>
        </div>

      </section>

      <section className="login-form-section">

        <form className="login-card" onSubmit={handleLogin}>

          <ShieldCheck size={42} color="#3b82f6" />

          <h2>Welcome back</h2>

          <p className="muted">
            Sign in to your inspection workspace.
          </p>

          <div className="form-field">
            <label htmlFor="email">Email address</label>

            <div className="login-input">
              <Mail size={18} />

              <input
                id="email"
                type="email"
                placeholder="operator@sightops.ai"
                value={email}
                onChange={e => setEmail(e.target.value)}
                autoComplete="username"
                required
              />
            </div>
          </div>

          <div className="form-field">
            <label htmlFor="password">Password</label>

            <div className="login-input">
              <Lock size={18} />

              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                placeholder="Enter your password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />

              <button
                type="button"
                className="password-toggle"
                aria-label="Toggle password visibility"
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword
                  ? <EyeOff size={18} />
                  : <Eye size={18} />}
              </button>
            </div>
          </div>

          {error && (
            <div className="login-error" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="primary-button login-button"
            disabled={loading}
          >
            {loading ? 'Signing in...' : 'Sign In'}
            <ArrowRight size={18} />
          </button>

          <div className="login-footer">
            SightOpsAI Vision Platform · v1.0
          </div>

        </form>

      </section>
    </div>
  );
}
