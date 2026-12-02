
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import {
  FolderKanban,
  ScanLine,
  CheckCircle,
  XCircle,
  Plus,
  RefreshCw
} from 'lucide-react';

import api from '../../services/api';

import type { Project } from '../../types/project';


interface SystemHealth {
  backend: string;
  database: string;
  database_type: string;
  status: string;
}


export default function Dashboard() {

  const navigate = useNavigate();

  const [projects, setProjects] = useState<Project[]>([]);

  const [health, setHealth] =
    useState<SystemHealth | null>(null);

  const [loading, setLoading] = useState(true);

  const [projectError, setProjectError] =
    useState('');

  const [healthError, setHealthError] =
    useState('');


  const loadDashboard = async () => {

    setLoading(true);
    setProjectError('');
    setHealthError('');

    const [projectResult, healthResult] =
      await Promise.allSettled([
        api.get<Project[]>('/projects/'),
        api.get<SystemHealth>('/health')
      ]);

    if (projectResult.status === 'fulfilled') {
      setProjects(projectResult.value.data);
    } else {
      setProjectError('Unable to load projects.');
    }

    if (healthResult.status === 'fulfilled') {
      setHealth(healthResult.value.data);
    } else {
      setHealth(null);
      setHealthError('System health unavailable.');
    }

    setLoading(false);
  };


  useEffect(() => {
    void loadDashboard();
  }, []);


  const stats = [
    {
      title: 'Total Projects',
      value: loading
        ? '...'
        : projectError
          ? '—'
          : projects.length,
      icon: FolderKanban,
      color: '#60a5fa'
    },
    {
      title: 'Total Inspections',
      value: '—',
      icon: ScanLine,
      color: '#a78bfa'
    },
    {
      title: 'Passed Inspections',
      value: '—',
      icon: CheckCircle,
      color: '#22c55e'
    },
    {
      title: 'Failed Inspections',
      value: '—',
      icon: XCircle,
      color: '#ef4444'
    }
  ];


  const systemStatus = [
    {
      name: 'FastAPI Backend',
      status: loading
        ? 'Checking...'
        : health?.backend === 'online'
          ? 'Online'
          : 'Unavailable',
      color: health?.backend === 'online'
        ? '#22c55e'
        : '#94a3b8'
    },
    {
      name: 'MongoDB Atlas',
      status: loading
        ? 'Checking...'
        : health?.database === 'connected'
          ? 'Connected'
          : health?.database === 'disconnected'
            ? 'Disconnected'
            : 'Unknown',
      color: health?.database === 'connected'
        ? '#22c55e'
        : health?.database === 'disconnected'
          ? '#ef4444'
          : '#94a3b8'
    },
    {
      name: 'USB Camera',
      status: 'Not configured',
      color: '#94a3b8'
    },
    {
      name: 'IP Camera',
      status: 'Not configured',
      color: '#94a3b8'
    },
    {
      name: 'AI Engine',
      status: 'Pending',
      color: '#eab308'
    },
    {
      name: 'PLC',
      status: 'Not configured',
      color: '#94a3b8'
    }
  ];


  return (
    <div className="dashboard-page">

      <div className="dashboard-heading">

        <div>
          <h1>Dashboard</h1>
          <p className="muted">
            Vision inspection platform overview
          </p>
        </div>

        <div className="dashboard-actions">

          <button
            className="refresh-button"
            onClick={loadDashboard}
            disabled={loading}
            aria-label="Refresh dashboard"
          >
            <RefreshCw size={18} />
          </button>

          <button
            className="primary-button"
            onClick={() => navigate('/create-demo')}
          >
            <Plus size={18} />
            Create Demo
          </button>

        </div>

      </div>


      <div className="stats-grid">

        {stats.map((stat) => (
          <div
            className="panel dashboard-stat"
            key={stat.title}
          >

            <div className="stat-top">
              <span>{stat.title}</span>

              <stat.icon
                size={22}
                color={stat.color}
              />
            </div>

            <div
              className="stat-value"
              style={{ color: stat.color }}
            >
              {stat.value}
            </div>

          </div>
        ))}

      </div>


      <div className="dashboard-grid">

        <div className="panel">

          <h3 className="panel-title">
            System Health
          </h3>

          {healthError && (
            <p className="dashboard-error">
              {healthError}
            </p>
          )}

          {systemStatus.map((item) => (
            <div
              className="system-row"
              key={item.name}
            >

              <div className="system-name">

                <span
                  className="system-indicator"
                  style={{
                    backgroundColor: item.color
                  }}
                />

                {item.name}

              </div>

              <span style={{ color: item.color }}>
                {item.status}
              </span>

            </div>
          ))}

        </div>


        <div className="panel">

          <h3 className="panel-title">
            Recent Projects
          </h3>

          {loading ? (

            <p className="muted">
              Loading projects...
            </p>

          ) : projectError ? (

            <p className="dashboard-error">
              {projectError}
            </p>

          ) : projects.length === 0 ? (

            <div className="empty-state">

              <FolderKanban size={36} />

              <p>No projects available</p>

              <button
                className="primary-button"
                onClick={() =>
                  navigate('/create-demo')
                }
              >
                Create First Demo
              </button>

            </div>

          ) : (

            <div className="recent-projects">

              {projects.slice(0, 5).map((project) => (

                <div
                  className="recent-project"
                  key={project.id}
                >

                  <div className="project-icon">
                    <FolderKanban size={23} />
                  </div>

                  <div className="project-information">

                    <h4>{project.name}</h4>

                    <p>
                      {project.domain}
                      {' · '}
                      {project.inspection_type}
                    </p>

                  </div>

                  <span className="project-status">
                    {project.status}
                  </span>

                </div>

              ))}

            </div>

          )}

        </div>

      </div>

    </div>
  );
}
