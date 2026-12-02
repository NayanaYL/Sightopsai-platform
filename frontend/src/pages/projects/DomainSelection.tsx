
import { useEffect, useState } from 'react';

import {
  useNavigate,
  useSearchParams
} from 'react-router-dom';

import {
  CarFront,
  CircuitBoard,
  Pill,
  Layers,
  CheckCircle,
  ArrowLeft,
  ArrowRight,
  FolderKanban,
  LoaderCircle
} from 'lucide-react';

import type { LucideIcon } from 'lucide-react';

import projectService from '../../services/projectService';

import { useProjectStore } from '../../store/projectStore';

import type { InspectionDomain, Project } from '../../types/project';


const domainIcons: Record<string, LucideIcon> = {
  automotive: CarFront,
  'pcb-pcba': CircuitBoard,
  'food-pharma': Pill
};


export default function DomainSelection() {

  const navigate = useNavigate();

  const [searchParams] = useSearchParams();

  const activeProject = useProjectStore(
    (state) => state.activeProject
  );

  const setActiveProject = useProjectStore(
    (state) => state.setActiveProject
  );

  const projectId =
    searchParams.get('projectId') ||
    activeProject?.id;

  const [project, setProject] =
    useState<Project | null>(null);

  const [domains, setDomains] =
    useState<InspectionDomain[]>([]);

  const [domainsLoading, setDomainsLoading] =
    useState(true);

  const [selectedDomain, setSelectedDomain] =
    useState('');

  const [loadedProjectId, setLoadedProjectId] =
    useState<string>();

  const [saving, setSaving] =
    useState(false);

  const [error, setError] =
    useState('');
  const loading = Boolean(projectId && loadedProjectId !== projectId);

  useEffect(() => {
    let cancelled = false;

    projectService.getDomains()
      .then((items) => {
        if (!cancelled) setDomains(items);
      })
      .catch(() => {
        if (!cancelled) setError('Unable to load supported inspection domains.');
      })
      .finally(() => {
        if (!cancelled) setDomainsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {

    let cancelled = false;

    if (!projectId) {
      return;
    }
    const requestedProjectId = projectId;

    const loadProject = async () => {

      try {

        const data =
          await projectService.getById(requestedProjectId);

        if (cancelled) return;

        setProject(data);

        setSelectedDomain(data.domain || '');

        setActiveProject(data);

      } catch {

        if (!cancelled) {
          setProject(null);
          setError('Unable to load project.');
        }

      } finally {

        if (!cancelled) {
          setLoadedProjectId(requestedProjectId);
        }
      }
    };

    void loadProject();

    return () => {
      cancelled = true;
    };

  }, [projectId, setActiveProject]);


  const canContinue = domains.some((domain) => domain.name === selectedDomain);


  const handleContinue = async () => {

    if (!project || !canContinue || saving) {
      return;
    }

    const hasSavedConfiguration =
      (project.inspection_configurations?.length ?? 0) > 0 ||
      Boolean(project.inspection_type);

    if (
      project.domain &&
      project.domain !== selectedDomain &&
      hasSavedConfiguration &&
      !window.confirm(
        `This project has inspection setup saved for ${project.domain}. ` +
        'Changing the domain will not delete that saved setup, but it may not apply to the new domain. Continue?'
      )
    ) {
      return;
    }

    try {

      setSaving(true);
      setError('');

      const updatedProject =
        await projectService.update(
          project.id,
          {
            domain: selectedDomain
          }
        );

      setActiveProject(updatedProject);

      navigate(
        `/inspection-setup?projectId=${updatedProject.id}`
      );

    } catch {

      setError(
        'Unable to save domain. Please try again.'
      );

    } finally {

      setSaving(false);
    }
  };


  if (loading) {

    return (
      <div className="panel">

        <LoaderCircle
          className="loading-spinner"
          size={24}
        />

        <p className="muted">
          Loading project...
        </p>

      </div>
    );
  }


  if (!project) {

    return (
      <div className="panel empty-state">

        <Layers size={42} />

        <h2>No Active Project</h2>

        <p className="muted">
          {error ||
            'Create a demo before selecting an inspection domain.'}
        </p>

        <button
          className="primary-button"
          onClick={() => navigate('/create-demo')}
        >
          Create Demo
        </button>

      </div>
    );
  }


  return (

    <div className="domain-page">

      <div className="demo-heading">

        <Layers
          size={32}
          color="#60a5fa"
        />

        <div>

          <h1>Domain Selection</h1>

          <p className="muted">
            Select the industrial domain for
            your inspection project.
          </p>

        </div>

      </div>


      <div className="active-project-banner">

        <FolderKanban
          size={25}
          color="#60a5fa"
        />

        <div className="active-project-details">

          <span>ACTIVE PROJECT</span>

          <h3>{project.name}</h3>

        </div>

        <span className="project-status">
          {project.status}
        </span>

      </div>


      <div className="demo-stepper">

        <div className="demo-step completed">

          <CheckCircle size={27} />

          Project Details

        </div>

        <div className="step-line completed" />

        <div className="demo-step active">

          <span>2</span>

          Domain Selection

        </div>

        <div className="step-line" />

        <div className="demo-step">

          <span>3</span>

          Inspection Setup

        </div>

      </div>


      {domainsLoading ? (
        <div className="panel" role="status">Loading supported domains...</div>
      ) : (
      <div className="domain-grid">

        {domains.map((domain) => (

          <button

            type="button"

            key={domain.name}

            disabled={saving}

            aria-pressed={
              selectedDomain === domain.name
            }

            onClick={() =>
              setSelectedDomain(domain.name)
            }

            className={
              `domain-card
              ${
                selectedDomain === domain.name
                  ? 'selected'
                  : ''
              }`
            }

          >

            <div className="domain-card-header">

              <div className="domain-icon">

                {(() => {
                  const Icon = domainIcons[domain.id] ?? Layers;
                  return <Icon size={32} />;
                })()}

              </div>

              {selectedDomain === domain.name ? (

                <CheckCircle
                  size={24}
                  color="#60a5fa"
                />

              ) : (

                <span className="selection-circle" />

              )}

            </div>


            <h2>{domain.name}</h2>

            <p>{domain.description}</p>


            <div className="domain-features">

              {domain.categories.map((category) => (

                <span key={category.id}>

                  {category.name}

                </span>

              ))}

            </div>

          </button>

        ))}

      </div>
      )}


      {error && (

        <div className="demo-error" role="alert">

          {error}

        </div>

      )}


      <div className="domain-actions">

        <button

          className="secondary-button"

          onClick={() => navigate('/')}

          disabled={saving}

        >

          <ArrowLeft size={18} />

          Dashboard

        </button>


        <button

          className="primary-button"

          disabled={!canContinue || saving}

          onClick={handleContinue}

        >

          {saving ? (

            <>

              <LoaderCircle
                size={18}
                className="loading-spinner"
              />

              Saving Domain...

            </>

          ) : (

            <>

              Continue to Inspection Setup

              <ArrowRight size={18} />

            </>

          )}

        </button>

      </div>

    </div>
  );
}
