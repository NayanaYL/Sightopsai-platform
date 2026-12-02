import { useEffect, useMemo, useState } from 'react';
import axios from 'axios';
import {
  useNavigate,
  useSearchParams
} from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle,
  ClipboardCheck,
  FolderKanban,
  LoaderCircle,
  ScanSearch
} from 'lucide-react';

import projectService from '../../services/projectService';
import { useProjectStore } from '../../store/projectStore';
import type {
  InspectionDomain,
  InspectionOption,
  InspectionParameterValue,
  Project,
  ProjectInspectionConfigurations
} from '../../types/project';

type ParameterValues = Record<string, InspectionParameterValue>;

function getErrorMessage(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) return fallback;
  const detail: unknown = error.response?.data?.detail;
  if (Array.isArray(detail)) return detail.join(' ');
  if (typeof detail === 'string') return detail;
  return fallback;
}

function defaultParameters(option: InspectionOption): ParameterValues {
  return Object.fromEntries(
    option.configuration_schema.map((field) => [field.key, field.default])
  );
}

export default function InspectionSetup() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const activeProject = useProjectStore((state) => state.activeProject);
  const setActiveProject = useProjectStore((state) => state.setActiveProject);
  const projectId = searchParams.get('projectId') || activeProject?.id;

  const [project, setProject] = useState<Project | null>(null);
  const [domain, setDomain] = useState<InspectionDomain | null>(null);
  const [savedConfigurations, setSavedConfigurations] =
    useState<ProjectInspectionConfigurations | null>(null);
  const [selectedCategory, setSelectedCategory] = useState('');
  const [options, setOptions] = useState<InspectionOption[]>([]);
  const [selectedMethods, setSelectedMethods] = useState<string[]>([]);
  const [parametersByMethod, setParametersByMethod] =
    useState<Record<string, ParameterValues>>({});
  const [loadedProjectId, setLoadedProjectId] = useState<string>();
  const [loadedOptionsKey, setLoadedOptionsKey] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const loading = Boolean(projectId && loadedProjectId !== projectId);
  const currentOptionsKey = domain && selectedCategory
    ? `${domain.id}:${selectedCategory}`
    : '';
  const optionsLoading = Boolean(
    currentOptionsKey && loadedOptionsKey !== currentOptionsKey
  );

  useEffect(() => {
    let cancelled = false;

    if (!projectId) {
      return () => {
        cancelled = true;
      };
    }
    const requestedProjectId = projectId;

    async function loadProject() {
      try {
        const [projectData, domains, configurations] = await Promise.all([
          projectService.getById(requestedProjectId),
          projectService.getDomains(),
          projectService.getInspectionConfigurations(requestedProjectId)
        ]);
        if (cancelled) return;

        const selectedDomain = domains.find(
          (item) => item.name === projectData.domain
        );
        if (!selectedDomain) {
          setProject(projectData);
          setActiveProject(projectData);
          setError('Select a supported domain before configuring inspection methods.');
          return;
        }

        const preferredCategory = selectedDomain.categories.find(
          (item) => item.id === configurations.inspection_category
        );
        setProject(projectData);
        setActiveProject(projectData);
        setDomain(selectedDomain);
        setSavedConfigurations(configurations);
        setSelectedCategory(
          preferredCategory?.id ?? selectedDomain.categories[0]?.id ?? ''
        );
      } catch (loadError) {
        if (!cancelled) {
          setProject(null);
          setError(getErrorMessage(loadError, 'Unable to load project configuration.'));
        }
      } finally {
        if (!cancelled) setLoadedProjectId(requestedProjectId);
      }
    }

    void loadProject();
    return () => {
      cancelled = true;
    };
  }, [projectId, setActiveProject]);

  useEffect(() => {
    if (!domain || !selectedCategory) return;
    let cancelled = false;
    const requestedDomain = domain;
    const requestedCategory = selectedCategory;

    projectService.getInspectionOptions(requestedDomain.id, requestedCategory)
      .then((items) => {
        if (cancelled) return;
        setOptions(items);

        const savedGroup = savedConfigurations?.configurations.find(
          (item) =>
            item.domain === requestedDomain.name &&
            item.category === requestedCategory
        );
        const savedMethods = savedGroup?.methods ?? [];
        const legacyMethod = savedMethods.length === 0
          ? items.find(
            (item) =>
              item.name === project?.inspection_type &&
              requestedDomain.name === 'Automotive'
          )
          : undefined;
        const selectedIds = savedMethods.length > 0
          ? savedMethods.map((item) => item.method_id)
          : legacyMethod
            ? [legacyMethod.id]
            : [];
        const savedById = new Map(
          savedMethods.map((item) => [item.method_id, item.parameters])
        );

        setSelectedMethods(
          selectedIds.filter((id) => items.some((item) => item.id === id))
        );
        setParametersByMethod((current) => {
          const next = { ...current };
          for (const option of items) {
            next[option.id] = savedById.get(option.id) ?? (
              savedGroup
                ? current[option.id] ?? defaultParameters(option)
                : defaultParameters(option)
            );
          }
          return next;
        });
      })
      .catch((loadError: unknown) => {
        if (!cancelled) {
          setOptions([]);
          setError(getErrorMessage(loadError, 'Unable to load inspection methods.'));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadedOptionsKey(`${requestedDomain.id}:${requestedCategory}`);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [domain, selectedCategory, savedConfigurations, project]);

  const selectedCategoryInfo = useMemo(
    () => domain?.categories.find((category) => category.id === selectedCategory),
    [domain, selectedCategory]
  );
  const activeSavedGroup = useMemo(
    () => savedConfigurations?.configurations.find(
      (item) => item.domain === domain?.name && item.category === selectedCategory
    ),
    [savedConfigurations, domain, selectedCategory]
  );
  const incompatibleSavedMethods = useMemo(
    () => activeSavedGroup?.methods.filter(
      (method) => !options.some((option) => option.id === method.method_id)
    ) ?? [],
    [activeSavedGroup, options]
  );

  const handleCategoryChange = (categoryId: string) => {
    if (categoryId === selectedCategory) return;
    if (
      domain?.name === 'PCB / PCBA' &&
      selectedMethods.length > 0 &&
      !window.confirm(
        'Switching PCB sides changes the active inspection methods. ' +
        'Saved configurations for both sides will be retained, but unsaved edits on the current side will not be saved. Continue?'
      )
    ) {
      return;
    }
    setError('');
    setSelectedMethods([]);
    setSelectedCategory(categoryId);
  };

  const toggleMethod = (option: InspectionOption) => {
    setSelectedMethods((current) =>
      current.includes(option.id)
        ? current.filter((id) => id !== option.id)
        : [...current, option.id]
    );
    setParametersByMethod((current) => ({
      ...current,
      [option.id]: current[option.id] ?? defaultParameters(option)
    }));
  };

  const updateParameter = (
    methodId: string,
    key: string,
    value: InspectionParameterValue
  ) => {
    setParametersByMethod((current) => ({
      ...current,
      [methodId]: { ...current[methodId], [key]: value }
    }));
  };

  const handleSave = async () => {
    if (!project || !domain || selectedMethods.length === 0 || saving) return;

    const configuration = {
      domain: domain.name,
      category: selectedCategory,
      methods: selectedMethods.map((methodId) => ({
        method_id: methodId,
        parameters: parametersByMethod[methodId] ?? {}
      }))
    };

    try {
      setSaving(true);
      setError('');
      const validation =
        await projectService.validateInspectionConfiguration(project.id, configuration);
      if (!validation.valid) {
        setError(validation.errors.join(' '));
        return;
      }
      await projectService.saveInspectionConfiguration(project.id, configuration);
      const updatedProject = await projectService.getById(project.id);
      setProject(updatedProject);
      setActiveProject(updatedProject);
      navigate(`/models?projectId=${encodeURIComponent(updatedProject.id)}`);
    } catch (saveError) {
      setError(getErrorMessage(saveError, 'Unable to validate or save inspection configuration.'));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="panel" role="status">
        <LoaderCircle size={24} className="loading-spinner" />
        <p className="muted">Loading project configuration...</p>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="panel empty-state">
        <ScanSearch size={42} />
        <h2>No Active Project</h2>
        <p className="muted">
          {error || 'Create a demo before configuring inspection.'}
        </p>
        <button className="primary-button" onClick={() => navigate('/create-demo')}>
          Create Demo
        </button>
      </div>
    );
  }

  if (!domain) {
    return (
      <div className="panel empty-state">
        <ScanSearch size={42} />
        <h2>Choose an Inspection Domain</h2>
        <p className="muted">{error || 'Select a domain to continue.'}</p>
        <button
          className="primary-button"
          onClick={() => navigate(`/domain-selection?projectId=${project.id}`)}
        >
          Select Domain
        </button>
      </div>
    );
  }

  return (
    <div className="inspection-setup-page">
      <div className="demo-heading">
        <ScanSearch size={32} color="#60a5fa" />
        <div>
          <h1>Inspection Setup</h1>
          <p className="muted">
            Select compatible methods and configure project-specific parameters.
          </p>
        </div>
      </div>

      <div className="active-project-banner">
        <FolderKanban size={26} color="#60a5fa" />
        <div className="active-project-details">
          <span>ACTIVE PROJECT</span>
          <h3>{project.name}</h3>
          <p className="inspection-domain-label">Domain: {domain.name}</p>
        </div>
        <span className="project-status">{project.status}</span>
      </div>

      <div className="demo-stepper">
        <div className="demo-step completed"><CheckCircle size={27} />Project Details</div>
        <div className="step-line completed" />
        <div className="demo-step completed"><CheckCircle size={27} />Domain Selection</div>
        <div className="step-line completed" />
        <div className="demo-step active"><span>3</span>Inspection Setup</div>
      </div>

      <section className="inspection-section-heading">
        <h2>{domain.name} Inspection Configuration</h2>
        <p className="muted">{domain.description}</p>
      </section>

      {domain.categories.length > 1 && (
        <div className="inspection-category-selector" aria-label="Inspection category">
          {domain.categories.map((category) => (
            <button
              type="button"
              key={category.id}
              className={`category-button ${category.id === selectedCategory ? 'selected' : ''}`}
              aria-pressed={category.id === selectedCategory}
              onClick={() => handleCategoryChange(category.id)}
              disabled={saving}
              title={category.description}
            >
              {category.name}
            </button>
          ))}
        </div>
      )}

      {selectedCategoryInfo && (
        <p className="muted inspection-category-description">
          {selectedCategoryInfo.description}
        </p>
      )}

      {selectedCategoryInfo?.primary_group && (
        <h3 className="inspection-primary-group">
          {selectedCategoryInfo.primary_group}
        </h3>
      )}

      {(incompatibleSavedMethods.length > 0 ||
        (activeSavedGroup?.archived_methods?.length ?? 0) > 0) && (
        <div className="demo-info" role="status">
          <ClipboardCheck size={20} />
          <p>
            This side has saved inspection settings from an older or incompatible
            configuration. They are preserved and excluded from the selectable methods.
            Review before saving a replacement.
          </p>
        </div>
      )}

      {domain.name === 'Food & Pharma' && (
        <div className="demo-info" role="note">
          <ClipboardCheck size={20} />
          <p>
            Visual inspection does not establish pharmaceutical safety, sterility,
            or regulatory compliance.
          </p>
        </div>
      )}

      {domain.name === 'Automotive' && selectedMethods.includes('automotive.measurements') && (
        <div className="demo-info" role="note">
          <ClipboardCheck size={20} />
          <p>
            Single-camera measurements are two-dimensional. Real-world units require
            valid calibration; perspective and lens distortion can affect results.
          </p>
        </div>
      )}

      {optionsLoading ? (
        <div className="panel" role="status">Loading inspection methods...</div>
      ) : (
        <>
          <div className="inspection-type-grid">
            {options.map((option) => {
              const isSelected = selectedMethods.includes(option.id);
              return (
                <button
                  type="button"
                  key={option.id}
                  className={`domain-card inspection-type-card ${isSelected ? 'selected' : ''}`}
                  aria-pressed={isSelected}
                  onClick={() => toggleMethod(option)}
                  disabled={saving}
                >
                  <div className="domain-card-header">
                    <div className="domain-icon"><ScanSearch size={28} /></div>
                    {isSelected
                      ? <CheckCircle size={24} color="#60a5fa" />
                      : <span className="selection-circle" />}
                  </div>
                  <h2>{option.name}</h2>
                  <p>{option.description}</p>
                  <div className="inspection-engine">
                    <span>Execution readiness</span>
                    <strong>{option.implementation_status}</strong>
                  </div>
                  <div className="domain-features">
                    {option.supported_engines.map((engine) => (
                      <span key={engine}>{engine}</span>
                    ))}
                  </div>
                </button>
              );
            })}
          </div>

          {options.length === 0 && (
            <div className="panel muted">No inspection methods are registered for this category.</div>
          )}

          {selectedMethods.map((methodId) => {
            const option = options.find((item) => item.id === methodId);
            if (!option) return null;
            return (
              <details className="inspection-configuration-panel" key={methodId} open>
                <summary>
                  <span>{option.name} Configuration</span>
                  <span className="readiness-status">{option.implementation_status}</span>
                </summary>
                <p className="muted">{option.readiness_note}</p>
                <p className="muted">
                  Required hardware: {option.required_hardware.join(', ')}
                </p>
                <div className="configuration-fields">
                  {option.configuration_schema.map((field) => {
                    const value =
                      parametersByMethod[methodId]?.[field.key] ?? field.default;
                    const inputId = `${methodId}-${field.key}`;
                    return (
                      <div className="configuration-field" key={field.key}>
                        <label htmlFor={inputId}>
                          {field.label}{field.required && <span className="required"> *</span>}
                        </label>
                        {field.type === 'boolean' ? (
                          <input
                            id={inputId}
                            type="checkbox"
                            checked={Boolean(value)}
                            onChange={(event) =>
                              updateParameter(methodId, field.key, event.target.checked)
                            }
                          />
                        ) : field.type === 'select' ? (
                          <select
                            id={inputId}
                            value={typeof value === 'string' ? value : ''}
                            onChange={(event) =>
                              updateParameter(methodId, field.key, event.target.value)
                            }
                          >
                            {(field.options ?? []).map((item) => (
                              <option key={item} value={item}>{item}</option>
                            ))}
                          </select>
                        ) : field.type === 'multiselect' ? (
                          field.options && field.options.length > 0 ? (
                            <select
                              id={inputId}
                              multiple
                              value={Array.isArray(value) ? value : []}
                              onChange={(event) =>
                                updateParameter(
                                  methodId,
                                  field.key,
                                  Array.from(event.currentTarget.selectedOptions, (item) => item.value)
                                )
                              }
                            >
                              {field.options.map((item) => (
                                <option key={item} value={item}>{item}</option>
                              ))}
                            </select>
                          ) : (
                            <input
                              id={inputId}
                              type="text"
                              value={Array.isArray(value) ? value.join(', ') : ''}
                              placeholder="Enter comma-separated class names"
                              onChange={(event) =>
                                updateParameter(
                                  methodId,
                                  field.key,
                                  event.target.value.split(',').map((item) => item.trim()).filter(Boolean)
                                )
                              }
                            />
                          )
                        ) : (
                          <input
                            id={inputId}
                            type={field.type === 'number' || field.type === 'integer'
                              ? 'number'
                              : 'text'}
                            value={value === null || value === undefined ? '' : String(value)}
                            min={field.minimum}
                            max={field.maximum}
                            step={field.type === 'integer'
                              ? 1
                              : field.type === 'number' ? 'any' : undefined}
                            required={field.required}
                            onChange={(event) => {
                              const nextValue = field.type === 'number' || field.type === 'integer'
                                ? event.target.value === '' ? null : Number(event.target.value)
                                : event.target.value;
                              updateParameter(methodId, field.key, nextValue);
                            }}
                          />
                        )}
                        {field.help_text && <small className="muted">{field.help_text}</small>}
                      </div>
                    );
                  })}
                </div>
              </details>
            );
          })}
        </>
      )}

      {error && <div className="demo-error" role="alert">{error}</div>}

      <div className="domain-actions">
        <button
          className="secondary-button"
          disabled={saving}
          onClick={() => navigate(`/domain-selection?projectId=${project.id}`)}
        >
          <ArrowLeft size={18} />
          Back to Domain Selection
        </button>
        <button
          className="primary-button"
          disabled={selectedMethods.length === 0 || saving || optionsLoading}
          onClick={() => void handleSave()}
        >
          {saving ? (
            <><LoaderCircle size={18} className="loading-spinner" />Validating and Saving...</>
          ) : (
            <>Save and Continue to AI Model Library<ArrowRight size={18} /></>
          )}
        </button>
      </div>
    </div>
  );
}
