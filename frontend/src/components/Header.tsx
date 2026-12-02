
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import {
  Bell,
  CircleUserRound,
  LogOut
} from 'lucide-react';

import api from '../services/api';

export default function Header() {
  const navigate = useNavigate();
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const response = await api.get('/health');
        setOnline(response.data.backend === 'online');
      } catch {
        setOnline(false);
      }
    };

    void checkHealth();

    const interval = setInterval(checkHealth, 15000);

    return () => clearInterval(interval);
  }, []);

  function handleLogout() {
    sessionStorage.removeItem('access_token');
    navigate('/login', { replace: true });
  }

  return (
    <header className="header">
      <div>
        <h3>Vision Inspection Platform</h3>
        <p className="muted" style={{ marginTop: 5 }}>
          Industrial AI Workspace
        </p>
      </div>

      <div className="header-actions">

        <div className="status">
          <span
            className="status-dot"
            style={{
              background: online === null
                ? '#f59e0b'
                : online ? '#22c55e' : '#ef4444'
            }}
          />

          {online === null
            ? 'Connecting'
            : online ? 'Backend Online' : 'Backend Offline'}
        </div>

        <Bell size={20} color="#94a3b8" />

        <div className="status">
          <CircleUserRound size={28} />
          <div>
            <strong>Operator</strong>
            <p className="muted">Local workspace</p>
          </div>
        </div>

        <button
          onClick={handleLogout}
          title="Logout"
          aria-label="Logout"
          style={{
            background: 'transparent',
            border: 'none',
            color: '#94a3b8'
          }}
        >
          <LogOut size={20} />
        </button>

      </div>
    </header>
  );
}
