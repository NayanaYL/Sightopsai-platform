import { useEffect, useState } from 'react';
import CreateDemo from './pages/projects/CreateDemo';
import DomainSelection from './pages/projects/DomainSelection';
import InspectionSetup from './pages/inspection/InspectionSetup';
import ModelLibrary from './pages/models/ModelLibrary';
import api from './services/api';
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  Outlet
} from 'react-router-dom';

import Login from './pages/auth/Login';
import MainLayout from './layouts/MainLayout';
import Dashboard from './pages/dashboard/Dashboard';


function ProtectedRoute() {
  const [authStatus, setAuthStatus] = useState<
    'checking' | 'authenticated' | 'unauthenticated' | 'unavailable'
  >('checking');

  useEffect(() => {
    async function verifySession() {
      const token = sessionStorage.getItem('access_token');

      if (!token) {
        setAuthStatus('unauthenticated');
        return;
      }

      try {
        await api.get('/auth/me');
        setAuthStatus('authenticated');
      } catch (error: any) {
        if (error.response?.status === 401) {
          sessionStorage.removeItem('access_token');
          setAuthStatus('unauthenticated');
        } else {
          setAuthStatus('unavailable');
        }
      }
    }

    void verifySession();
  }, []);

  if (authStatus === 'checking') {
    return (
      <div style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        background: '#080f1c',
        color: '#94a3b8'
      }}>
        Verifying session...
      </div>
    );
  }

  if (authStatus === 'unavailable') {
    return (
      <div style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        background: '#080f1c',
        color: '#94a3b8'
      }}>
        <div>
          <p>Unable to verify session. Check the backend.</p>
          <button
            className="primary-button"
            onClick={() => window.location.reload()}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return authStatus === 'authenticated'
    ? <Outlet />
    : <Navigate to="/login" replace />;
}


function ComingSoon({ title }: { title: string }) {
  return (
    <div className="panel">
      <h1>{title}</h1>
      <p className="muted" style={{ marginTop: 16 }}>
        This module is currently under development.
      </p>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>

        <Route path="/login" element={<Login />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<MainLayout />}>

            <Route index element={<Dashboard />} />
            <Route
  path="create-demo"
  element={<CreateDemo />}
/>
            <Route
  path="domain-selection"
  element={<DomainSelection />}
/>
            <Route
  path="inspection-setup"
  element={<InspectionSetup />}
/>
            <Route path="models" element={<ModelLibrary />} />
            <Route path="hardware" element={<ComingSoon title="Hardware Setup" />} />
            <Route path="connectivity" element={<ComingSoon title="Connectivity" />} />
            <Route path="image-capture" element={<ComingSoon title="Image Capture" />} />
            <Route path="results" element={<ComingSoon title="Inspection Results" />} />
            <Route path="traceability" element={<ComingSoon title="Traceability Database" />} />
            <Route path="plc-output" element={<ComingSoon title="PLC Output" />} />
            <Route path="projects" element={<ComingSoon title="Projects" />} />
            <Route path="live-inspection" element={<ComingSoon title="Live Inspection" />} />
            <Route path="settings" element={<ComingSoon title="Settings" />} />

          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />

      </Routes>
    </BrowserRouter>
  );
}
