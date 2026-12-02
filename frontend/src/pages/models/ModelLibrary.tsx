import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent, PointerEvent } from 'react';
import axios from 'axios';
import { useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  CircleHelp,
  Cpu,
  Database,
  FileUp,
  LoaderCircle,
  Plus,
  Save,
  ScanLine,
  Trash2,
  Upload,
  X
} from 'lucide-react';

import modelLibraryService from '../../services/modelLibraryService';
import projectService from '../../services/projectService';
import { useProjectStore } from '../../store/projectStore';
import type {
  DatasetAnnotation,
  DatasetImage,
  DatasetRecord,
  DatasetValidation,
  DatasetVersion,
  EngineRecord,
  ImageAnnotationRecord,
  ModelRecord,
  ModelTask,
  ProjectModelConfiguration,
  TrainingReadiness
} from '../../types/modelLibrary';
import type {
  InspectionDomain,
  InspectionOption,
  Project
} from '../../types/project';

type Tab = 'models' | 'datasets' | 'training';
type Notice = { kind: 'error' | 'success' | 'info'; text: string };
type MethodModelState = {
  engine_ids: string[];
  model_ids: string[];
  decision_strategy: 'primary' | 'all_agree' | 'majority' | 'primary_with_fallback' | 'manual_review';
  primary_engine_id: string | null;
};

function errorText(error: unknown, fallback: string): string {
  if (!axios.isAxiosError(error)) return fallback;
  const detail: unknown = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => (
      typeof item === 'string'
        ? item
        : typeof item === 'object' && item !== null && 'msg' in item
          ? String(item.msg)
          : ''
    )).filter(Boolean).join(' ');
  }
  if (detail && typeof detail === 'object' && 'message' in detail) {
    return String(detail.message);
  }
  return fallback;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
}

function ModelLibrary() {
  const [searchParams] = useSearchParams();
  const activeProject = useProjectStore((state) => state.activeProject);
  const setActiveProject = useProjectStore((state) => state.setActiveProject);
  const projectId = searchParams.get('projectId') || activeProject?.id;

  const [tab, setTab] = useState<Tab>('models');
  const [project, setProject] = useState<Project | null>(null);
  const [projectConfig, setProjectConfig] = useState<ProjectModelConfiguration | null>(null);
  const [domains, setDomains] = useState<InspectionDomain[]>([]);
  const [allOptions, setAllOptions] = useState<InspectionOption[]>([]);
  const [options, setOptions] = useState<InspectionOption[]>([]);
  const [engines, setEngines] = useState<EngineRecord[]>([]);
  const [models, setModels] = useState<ModelRecord[]>([]);
  const [datasets, setDatasets] = useState<DatasetRecord[]>([]);
  const [selectedDataset, setSelectedDataset] = useState<DatasetRecord | null>(null);
  const [datasetImages, setDatasetImages] = useState<DatasetImage[]>([]);
  const [datasetVersions, setDatasetVersions] = useState<DatasetVersion[]>([]);
  const [selectedImage, setSelectedImage] = useState<DatasetImage | null>(null);
  const [imageUrl, setImageUrl] = useState('');
  const [annotation, setAnnotation] = useState<ImageAnnotationRecord | null>(null);
  const [validation, setValidation] = useState<DatasetValidation | null>(null);
  const [trainingReadiness, setTrainingReadiness] = useState<TrainingReadiness | null>(null);
  const [trainingJobs, setTrainingJobs] = useState<Record<string, unknown>[]>([]);
  const [methodModels, setMethodModels] = useState<Record<string, MethodModelState>>({});
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [datasetFiles, setDatasetFiles] = useState<File[]>([]);
  const [className, setClassName] = useState('');
  const [draftStart, setDraftStart] = useState<{ x: number; y: number } | null>(null);
  const [draftBox, setDraftBox] = useState<number[] | null>(null);
  const [selectedClassId, setSelectedClassId] = useState(0);
  const [ocrText, setOcrText] = useState('');
  const [negativeExample, setNegativeExample] = useState(false);

  const [modelForm, setModelForm] = useState({
    name: '',
    version: '1.0',
    description: '',
    architecture: 'YOLO',
    task: 'detection' as ModelTask,
    methodIds: [] as string[],
    classes: ''
  });
  const [modelDomain, setModelDomain] = useState('');
  const [datasetForm, setDatasetForm] = useState({
    name: '',
    description: '',
    domain: '',
    category: '',
    methodIds: [] as string[],
    task: 'detection' as ModelTask
  });
  const annotationStage = useRef<HTMLDivElement>(null);

  const selectedDomain = useMemo(
    () => domains.find((item) => item.name === datasetForm.domain) ?? null,
    [domains, datasetForm.domain]
  );
  const activeMethods = useMemo(() => {
    if (!projectConfig) return [];
    const activeIds = projectConfig.inspection_methods;
    return options.filter((option) => activeIds.includes(option.id));
  }, [options, projectConfig]);

  const loadModelsAndRegistry = useCallback(async () => {
    const [modelRows, registry] = await Promise.all([
      modelLibraryService.getModels(project?.domain),
      modelLibraryService.getRegistry(
        project?.domain,
        projectConfig?.inspection_category,
        projectConfig?.inspection_methods
      )
    ]);
    setModels(modelRows);
    setEngines(registry.engines);
  }, [project?.domain, projectConfig?.inspection_category, projectConfig?.inspection_methods]);

  const loadDatasets = useCallback(async () => {
    const rows = await modelLibraryService.getDatasets();
    setDatasets(rows);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setNotice(null);
      try {
        const [domainRows, modelRows, datasetRows, readiness, jobs] = await Promise.all([
          projectService.getDomains(),
          modelLibraryService.getModels(),
          modelLibraryService.getDatasets(),
          modelLibraryService.getTrainingReadiness(),
          modelLibraryService.getTrainingJobs()
        ]);
        if (cancelled) return;
        setDomains(domainRows);
        const methodOptionGroups = await Promise.all(
          domainRows.flatMap((domain) => domain.categories.map((category) =>
            projectService.getInspectionOptions(domain.id, category.id)
          ))
        );
        if (cancelled) return;
        setAllOptions(
          Array.from(
            new Map(methodOptionGroups.flat().map((option) => [option.id, option])).values()
          )
        );
        setModels(modelRows);
        setDatasets(datasetRows);
        setTrainingReadiness(readiness);
        setTrainingJobs(jobs);

        if (projectId) {
          const [projectData, configuration] = await Promise.all([
            projectService.getById(projectId),
            modelLibraryService.getProjectConfiguration(projectId)
          ]);
          if (cancelled) return;
          setProject(projectData);
          setActiveProject(projectData);
          setModelDomain(projectData.domain);
          const inspectionConfig = await projectService.getInspectionConfigurations(projectId);
          if (cancelled) return;
          const categoryId = configuration.inspection_category
            || inspectionConfig.inspection_category;
          const category = domainsById(domainRows, projectData.domain)?.categories.find(
            (item) => item.id === categoryId
          );
          const methodOptions = await projectService.getInspectionOptions(
            domainsById(domainRows, projectData.domain)?.id ?? projectData.domain,
            categoryId
          );
          if (cancelled) return;
          setOptions(methodOptions);
          const configured = inspectionConfig.configurations.find(
            (item) => item.domain === projectData.domain
              && item.category === categoryId
          );
          const selectedIds = configured?.methods.map((method) => method.method_id)
            ?? configuration.inspection_methods;
          const effectiveProjectConfiguration = {
            ...configuration,
            inspection_category: categoryId,
            inspection_methods: selectedIds
          };
          setProjectConfig(effectiveProjectConfiguration);
          const availableOptions = methodOptions.filter((option) => selectedIds.includes(option.id));
          if (availableOptions.length !== selectedIds.length) {
            setNotice({
              kind: 'info',
              text: 'Configure and save inspection methods first to manage their models here.'
            });
          }
          setDatasetForm((current) => ({
            ...current,
            domain: projectData.domain,
            category: categoryId
          }));
          if (!category) {
            setNotice({ kind: 'error', text: 'The project inspection category is unavailable.' });
          }
          const methodState: Record<string, MethodModelState> = {};
          for (const method of configuration.configuration.methods) {
            methodState[method.inspection_method_id] = {
              engine_ids: method.engine_ids,
              model_ids: method.model_ids,
              decision_strategy: method.decision_strategy as MethodModelState['decision_strategy'],
              primary_engine_id: method.primary_engine_id
            };
          }
          setMethodModels(methodState);
        } else {
          setProject(null);
          setProjectConfig(null);
          setOptions([]);
          setModelDomain(domainRows[0]?.name ?? '');
        }
      } catch (error) {
        if (!cancelled) {
          setNotice({ kind: 'error', text: errorText(error, 'Unable to load model library data.') });
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [projectId, setActiveProject]);

  useEffect(() => {
    const currentProject = project;
    if (!projectId || !currentProject) return;
    const projectSnapshot = currentProject;
    let cancelled = false;
    async function loadRegistry() {
      try {
        const [methodOptions, registry, modelRows] = await Promise.all([
          projectService.getInspectionOptions(
            domainsById(domains, projectSnapshot.domain)?.id ?? projectSnapshot.domain,
            projectConfig?.inspection_category
          ),
          modelLibraryService.getRegistry(
            projectSnapshot.domain,
            projectConfig?.inspection_category,
            projectConfig?.inspection_methods
          ),
          modelLibraryService.getModels(projectSnapshot.domain)
        ]);
        if (cancelled) return;
        setOptions(methodOptions);
        setEngines(registry.engines);
        setModels(modelRows);
      } catch (error) {
        if (!cancelled) {
          setNotice({ kind: 'error', text: errorText(error, 'Unable to load project inspection models.') });
        }
      }
    }
    void loadRegistry();
    return () => {
      cancelled = true;
    };
  }, [projectId, project, projectConfig?.inspection_category, projectConfig?.inspection_methods, domains]);

  useEffect(() => {
    const datasetId = selectedDataset?.id;
    if (!datasetId) return;
    const datasetIdentifier = datasetId;
    let cancelled = false;
    async function loadDataset() {
      try {
        const [dataset, images, versions] = await Promise.all([
          modelLibraryService.getDataset(datasetIdentifier),
          modelLibraryService.getImages(datasetIdentifier),
          modelLibraryService.getDatasetVersions(datasetIdentifier)
        ]);
        if (cancelled) return;
        setSelectedDataset(dataset);
        setDatasetImages(images);
        setDatasetVersions(versions);
        setValidation(null);
        setSelectedImage((previous) => (
          previous && images.some((image) => image.id === previous.id)
            ? images.find((image) => image.id === previous.id) ?? null
            : images[0] ?? null
        ));
      } catch (error) {
        if (!cancelled) {
          setNotice({ kind: 'error', text: errorText(error, 'Unable to load dataset details.') });
        }
      }
    }
    void loadDataset();
    return () => {
      cancelled = true;
    };
  }, [selectedDataset?.id]);

  useEffect(() => {
    const datasetId = selectedDataset?.id;
    const imageId = selectedImage?.id;
    if (!datasetId || !imageId) return;
    const datasetIdentifier = datasetId;
    const imageIdentifier = imageId;
    let cancelled = false;
    let objectUrl = '';
    async function loadImage() {
      try {
        const [url, annotations] = await Promise.all([
          modelLibraryService.getImageUrl(datasetIdentifier, imageIdentifier),
          modelLibraryService.getImageAnnotations(datasetIdentifier, imageIdentifier)
        ]);
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setImageUrl(url);
        setAnnotation(annotations);
        setNegativeExample(annotations.negative_example);
      } catch (error) {
        if (!cancelled) {
          setNotice({ kind: 'error', text: errorText(error, 'Unable to load image annotations.') });
        }
      }
    }
    void loadImage();
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [selectedDataset?.id, selectedImage?.id]);

  const refreshModels = async () => {
    await loadModelsAndRegistry();
    setNotice({ kind: 'success', text: 'Model registry refreshed.' });
  };

  const checkModelReadiness = async (model: ModelRecord) => {
    try {
      const readiness = await modelLibraryService.getModelReadiness(model.id);
      setNotice({
        kind: readiness.execution_ready ? 'success' : 'info',
        text: `${model.name}: ${readiness.detail} File integrity: ${readiness.file_integrity.sha256_matches ? 'verified' : 'not verified'}.`
      });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to verify model readiness.') });
    }
  };

  const submitModel = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!importFile || modelForm.methodIds.length === 0) {
      setNotice({ kind: 'error', text: 'Select a model file and at least one compatible inspection method.' });
      return;
    }
    setWorking(true);
    setNotice(null);
    try {
      await modelLibraryService.importModel({
        name: modelForm.name,
        version: modelForm.version,
        description: modelForm.description,
        architecture: modelForm.architecture,
        task: modelForm.task,
        supported_domain: project?.domain || modelDomain,
        supported_inspection_methods: modelForm.methodIds,
        supported_classes: modelForm.classes.split(',').map((item) => item.trim()).filter(Boolean)
      }, importFile);
      setImportFile(null);
      setModelForm((current) => ({
        ...current,
        name: '',
        description: '',
        methodIds: [],
        classes: ''
      }));
      await loadModelsAndRegistry();
      setNotice({
        kind: 'success',
        text: 'Model imported into quarantine. It is not executable until an isolated, trusted initializer is configured.'
      });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Model import failed.') });
    } finally {
      setWorking(false);
    }
  };

  const submitProjectConfiguration = async () => {
    if (!projectId || !projectConfig) return;
    setWorking(true);
    setNotice(null);
    try {
      const methods = projectConfig.inspection_methods.map((methodId) => {
        const current = methodModels[methodId];
        const compatibleEngines = engines.filter((engine) =>
          engine.compatible_methods.some((method) => method.id === methodId)
        );
        const engineIds = current?.engine_ids.length
          ? current.engine_ids
          : compatibleEngines.slice(0, 1).map((engine) => engine.id);
        const strategy = current?.decision_strategy ?? 'primary';
        const primaryEngineId = current?.primary_engine_id
          && engineIds.includes(current.primary_engine_id)
          ? current.primary_engine_id
          : engineIds[0] ?? null;
        return {
          inspection_method_id: methodId,
          engine_ids: engineIds,
          model_ids: current?.model_ids ?? [],
          parameters: {},
          decision_strategy: strategy,
          primary_engine_id: strategy === 'manual_review' ? null : primaryEngineId
        };
      });
      const saved = await modelLibraryService.saveProjectConfiguration(projectId, methods);
      setProjectConfig(saved);
      setNotice({ kind: 'success', text: 'Project model configuration saved.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to save project model configuration.') });
    } finally {
      setWorking(false);
    }
  };

  const createDataset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datasetForm.domain || !datasetForm.category || datasetForm.methodIds.length === 0) {
      setNotice({ kind: 'error', text: 'Select a domain, category, and at least one inspection method.' });
      return;
    }
    setWorking(true);
    setNotice(null);
    try {
      const dataset = await modelLibraryService.createDataset({
        name: datasetForm.name,
        description: datasetForm.description,
        version: '1.0',
        domain: datasetForm.domain,
        inspection_category: datasetForm.category,
        inspection_methods: datasetForm.methodIds,
        task: datasetForm.task,
        format: datasetForm.task === 'ocr' ? 'ocr_json' : 'yolo'
      });
      await loadDatasets();
      selectDatasetRecord(dataset);
      setDatasetForm((current) => ({ ...current, name: '', description: '', methodIds: [] }));
      setNotice({ kind: 'success', text: 'Dataset created.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to create dataset.') });
    } finally {
      setWorking(false);
    }
  };

  const uploadImages = async () => {
    if (!selectedDataset || datasetFiles.length === 0) return;
    setWorking(true);
    setNotice(null);
    try {
      await modelLibraryService.uploadImages(selectedDataset.id, datasetFiles);
      setDatasetFiles([]);
      await reloadSelectedDataset();
      setNotice({ kind: 'success', text: 'Images uploaded and validated.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Image upload failed.') });
    } finally {
      setWorking(false);
    }
  };

  const addDatasetClass = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedDataset || !className.trim()) return;
    setWorking(true);
    try {
      await modelLibraryService.addClass(selectedDataset.id, className);
      setClassName('');
      await reloadSelectedDataset();
      setNotice({ kind: 'success', text: 'Class label added.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to add class label.') });
    } finally {
      setWorking(false);
    }
  };

  const saveAnnotations = async () => {
    if (!selectedDataset || !selectedImage || !annotation) return;
    setWorking(true);
    try {
      const saved = await modelLibraryService.saveImageAnnotations(
        selectedDataset.id,
        selectedImage.id,
        selectedDataset.task,
        annotation.annotations,
        negativeExample
      );
      setAnnotation(saved);
      await reloadSelectedDataset();
      setNotice({ kind: 'success', text: 'Annotations saved.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to save annotations.') });
    } finally {
      setWorking(false);
    }
  };

  const validateSelectedDataset = async () => {
    if (!selectedDataset) return;
    setWorking(true);
    try {
      const result = await modelLibraryService.validateDataset(selectedDataset.id);
      setValidation(result);
      setNotice({
        kind: result.status === 'invalid' ? 'error' : 'success',
        text: `Dataset validation: ${result.status.replaceAll('_', ' ')}.`
      });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Dataset validation failed.') });
    } finally {
      setWorking(false);
    }
  };

  const createDatasetSplit = async () => {
    if (!selectedDataset) return;
    setWorking(true);
    try {
      const version = await modelLibraryService.splitDataset(selectedDataset.id);
      setNotice({ kind: 'success', text: `Created YOLO dataset version ${version.name}.` });
      await reloadSelectedDataset();
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to create dataset version.') });
    } finally {
      setWorking(false);
    }
  };

  const reloadSelectedDataset = async () => {
    if (!selectedDataset) return;
    const [dataset, images, versions] = await Promise.all([
      modelLibraryService.getDataset(selectedDataset.id),
      modelLibraryService.getImages(selectedDataset.id),
      modelLibraryService.getDatasetVersions(selectedDataset.id)
    ]);
    setSelectedDataset(dataset);
    setDatasetImages(images);
    setDatasetVersions(versions);
    setDatasets((current) => current.map((item) => item.id === dataset.id ? dataset : item));
    setSelectedImage((current) => current
      ? images.find((image) => image.id === current.id) ?? null
      : images[0] ?? null);
  };

  const selectDatasetRecord = (dataset: DatasetRecord) => {
    setSelectedDataset(dataset);
    setSelectedImage(null);
    setImageUrl('');
    setAnnotation(null);
    setValidation(null);
    setDatasetVersions([]);
  };

  const saveDatasetDetails = async () => {
    if (!selectedDataset) return;
    setWorking(true);
    try {
      const saved = await modelLibraryService.updateDataset(selectedDataset.id, {
        name: selectedDataset.name,
        description: selectedDataset.description,
        version: selectedDataset.version
      });
      setSelectedDataset(saved);
      setDatasets((current) => current.map((item) => item.id === saved.id ? saved : item));
      setNotice({ kind: 'success', text: 'Dataset details updated.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to update dataset details.') });
    } finally {
      setWorking(false);
    }
  };

  const removeDataset = async () => {
    if (!selectedDataset) return;
    if (!window.confirm(`Permanently delete dataset "${selectedDataset.name}", its images, annotations, and versions?`)) return;
    setWorking(true);
    try {
      await modelLibraryService.deleteDataset(selectedDataset.id);
      setSelectedDataset(null);
      setSelectedImage(null);
      setImageUrl('');
      setAnnotation(null);
      setValidation(null);
      setDatasetVersions([]);
      await loadDatasets();
      setNotice({ kind: 'success', text: 'Dataset and its stored files were deleted.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to delete dataset.') });
    } finally {
      setWorking(false);
    }
  };

  const deleteSelectedImage = async () => {
    if (!selectedDataset || !selectedImage) return;
    if (!window.confirm(`Delete ${selectedImage.original_filename} and its annotations?`)) return;
    setWorking(true);
    try {
      await modelLibraryService.deleteImage(selectedDataset.id, selectedImage.id);
      setSelectedImage(null);
      setImageUrl('');
      setAnnotation(null);
      await reloadSelectedDataset();
      setNotice({ kind: 'success', text: 'Image and annotations deleted.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to delete image.') });
    } finally {
      setWorking(false);
    }
  };

  const updateMethodState = (methodId: string, update: Partial<MethodModelState>) => {
    setMethodModels((current) => ({
      ...current,
      [methodId]: {
        engine_ids: current[methodId]?.engine_ids ?? [],
        model_ids: current[methodId]?.model_ids ?? [],
        decision_strategy: current[methodId]?.decision_strategy ?? 'primary',
        primary_engine_id: current[methodId]?.primary_engine_id ?? null,
        ...update
      }
    }));
  };

  const startBox = (event: PointerEvent<HTMLDivElement>) => {
    if (!annotationStage.current || !selectedDataset || selectedDataset.task === 'ocr' && !ocrText.trim()) return;
    if (event.target !== event.currentTarget) return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width));
    const y = Math.min(1, Math.max(0, (event.clientY - bounds.top) / bounds.height));
    setDraftStart({ x, y });
    setDraftBox([x, y, 0, 0]);
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const moveBox = (event: PointerEvent<HTMLDivElement>) => {
    if (!draftStart || !annotationStage.current) return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width));
    const y = Math.min(1, Math.max(0, (event.clientY - bounds.top) / bounds.height));
    setDraftBox([
      (draftStart.x + x) / 2,
      (draftStart.y + y) / 2,
      Math.abs(x - draftStart.x),
      Math.abs(y - draftStart.y)
    ]);
  };

  const finishBox = (event: PointerEvent<HTMLDivElement>) => {
    if (!draftStart || !draftBox || !selectedDataset || !annotation) return;
    const [, , width, height] = draftBox;
    if (width > 0.003 && height > 0.003) {
      const next: DatasetAnnotation = selectedDataset.task === 'segmentation'
        ? {
          class_id: selectedClassId,
          polygon: [
            draftBox[0] - width / 2, draftBox[1] - height / 2,
            draftBox[0] + width / 2, draftBox[1] - height / 2,
            draftBox[0] + width / 2, draftBox[1] + height / 2,
            draftBox[0] - width / 2, draftBox[1] + height / 2
          ]
        }
        : {
          class_id: selectedClassId,
          bbox: draftBox,
          ...(selectedDataset.task === 'ocr' ? { text: ocrText.trim() } : {})
        };
      setAnnotation({
        ...annotation,
        negative_example: false,
        annotations: [...annotation.annotations, next]
      });
      setNegativeExample(false);
      setOcrText('');
    }
    setDraftStart(null);
    setDraftBox(null);
    if (annotationStage.current?.hasPointerCapture(event.pointerId)) {
      annotationStage.current.releasePointerCapture(event.pointerId);
    }
  };

  if (loading) {
    return <div className="empty-state"><LoaderCircle className="spin" /> Loading model library...</div>;
  }

  return (
    <div className="page-content model-library">
      <div className="page-heading">
        <div>
          <p className="eyebrow">AI DEVELOPMENT WORKSPACE</p>
          <h1>AI Model Library</h1>
          <p className="muted">
            Manage trained assets and datasets. No detections or validation results are fabricated.
          </p>
        </div>
        {project && (
          <div className="model-project-chip">
            <Boxes size={16} />
            <span>{project.name}</span>
            <small>{project.domain}</small>
          </div>
        )}
      </div>

      {notice && (
        <div className={`model-notice ${notice.kind}`} role="status">
          {notice.kind === 'error' ? <AlertTriangle size={17} /> : <CircleHelp size={17} />}
          <span>{notice.text}</span>
          <button aria-label="Dismiss notification" onClick={() => setNotice(null)}><X size={16} /></button>
        </div>
      )}

      <div className="model-tabs" role="tablist" aria-label="AI workspace sections">
        <button className={tab === 'models' ? 'active' : ''} onClick={() => setTab('models')}>
          <Cpu size={16} /> Models
        </button>
        <button className={tab === 'datasets' ? 'active' : ''} onClick={() => setTab('datasets')}>
          <Database size={16} /> Datasets & Annotation
        </button>
        <button className={tab === 'training' ? 'active' : ''} onClick={() => setTab('training')}>
          <ScanLine size={16} /> Training & Readiness
        </button>
      </div>

      {tab === 'models' && (
        <>
          <section className="panel model-library-section">
            <div className="section-heading">
              <div>
                <h2>Engine registry</h2>
                <p className="muted">Capability and dependency status from this backend environment.</p>
              </div>
              <button className="secondary-button" onClick={() => void refreshModels()}>Refresh</button>
            </div>
            <div className="engine-grid">
              {engines.map((engine) => (
                <article className="engine-card" key={engine.id}>
                  <div className="engine-card-top">
                    <strong>{engine.name}</strong>
                    <span className={`readiness-pill ${engine.dependencies_available ? 'available' : 'required'}`}>
                      {engine.status}
                    </span>
                  </div>
                  <p>{engine.detail}</p>
                  <small>Compatible methods: {engine.compatible_methods.map((method) => method.name).join(', ') || 'None'}</small>
                  <small>Devices: {engine.processing_devices.join(', ') || 'Unavailable'}</small>
                </article>
              ))}
              {engines.length === 0 && <p className="empty-state">No engines match the selected project methods.</p>}
            </div>
          </section>

          {project && projectConfig && (
            <section className="panel model-library-section">
              <div className="section-heading">
                <div>
                  <h2>Project model configuration</h2>
                  <p className="muted">Selections are scoped to this project and its saved inspection methods.</p>
                </div>
                <button className="primary-button" disabled={working || projectConfig.inspection_methods.length === 0} onClick={() => void submitProjectConfiguration()}>
                  <Save size={16} /> Save configuration
                </button>
              </div>
              {activeMethods.length === 0 ? (
                <div className="empty-state">No configured inspection methods are available for this project. Save methods in Inspection Setup first.</div>
              ) : (
                <div className="project-method-grid">
                  {activeMethods.map((method) => {
                    const compatibleEngines = engines.filter((engine) =>
                      engine.compatible_methods.some((item) => item.id === method.id)
                    );
                    const compatibleModels = models.filter((model) =>
                      model.supported_domain === project.domain
                      && model.supported_inspection_methods.includes(method.id)
                      && model.task !== 'ocr'
                    );
                    const current = methodModels[method.id] ?? {
                      engine_ids: [],
                      model_ids: [],
                      decision_strategy: 'primary' as const,
                      primary_engine_id: null
                    };
                    return (
                      <article className="method-model-card" key={method.id}>
                        <div>
                          <h3>{method.name}</h3>
                          <p className="muted">{method.readiness_note}</p>
                        </div>
                        <div className="form-field">
                          <span>Compatible engines</span>
                          <div className="checkbox-list">
                            {compatibleEngines.map((engine) => (
                              <label key={engine.id}>
                                <input
                                  type="checkbox"
                                  checked={current.engine_ids.includes(engine.id)}
                                  onChange={() => {
                                    const nextIds = current.engine_ids.includes(engine.id)
                                      ? current.engine_ids.filter((id) => id !== engine.id)
                                      : [...current.engine_ids, engine.id];
                                    updateMethodState(method.id, {
                                      engine_ids: nextIds,
                                      primary_engine_id: nextIds.includes(current.primary_engine_id ?? '')
                                        ? current.primary_engine_id
                                        : nextIds[0] ?? null
                                    });
                                  }}
                                />
                                {engine.name} — {engine.status}
                              </label>
                            ))}
                          </div>
                        </div>
                        <div className="form-field">
                          <span>Trained models</span>
                          <div className="checkbox-list">
                            {compatibleModels.map((model) => (
                              <label key={model.id}>
                                <input
                                  type="checkbox"
                                  checked={current.model_ids.includes(model.id)}
                                  onChange={() => updateMethodState(method.id, {
                                    model_ids: current.model_ids.includes(model.id)
                                      ? current.model_ids.filter((id) => id !== model.id)
                                      : [...current.model_ids, model.id]
                                  })}
                                />
                                {model.name} {model.version} — {model.readiness_status}
                              </label>
                            ))}
                            {compatibleModels.length === 0 && <small>No compatible model files registered.</small>}
                          </div>
                        </div>
                        <label className="form-field">
                          Decision strategy
                          <select
                            value={current.decision_strategy}
                            onChange={(event) => updateMethodState(method.id, {
                              decision_strategy: event.target.value as MethodModelState['decision_strategy']
                            })}
                          >
                            <option value="primary">Primary engine</option>
                            <option value="primary_with_fallback">Primary with fallback</option>
                            <option value="all_agree">All engines agree</option>
                            <option value="majority">Majority vote</option>
                            <option value="manual_review">Manual review</option>
                          </select>
                        </label>
                        {current.decision_strategy !== 'manual_review' && (
                          <label className="form-field">
                            Primary engine
                            <select
                              value={current.primary_engine_id ?? ''}
                              onChange={(event) => updateMethodState(method.id, {
                                primary_engine_id: event.target.value || null
                              })}
                            >
                              <option value="">Select primary engine</option>
                              {compatibleEngines.filter((engine) => current.engine_ids.includes(engine.id)).map((engine) => (
                                <option key={engine.id} value={engine.id}>{engine.name}</option>
                              ))}
                            </select>
                          </label>
                        )}
                        {compatibleModels.length === 0 && (
                          <p className="inline-warning"><AlertTriangle size={14} /> No compatible trained model registered.</p>
                        )}
                      </article>
                    );
                  })}
                </div>
              )}
              <p className="readiness-footnote">
                Configuration can be saved without weights. Methods remain <strong>Model Required</strong> until a compatible, trusted execution runtime is configured.
              </p>
            </section>
          )}

          <div className="model-columns">
            <section className="panel model-library-section">
              <div className="section-heading">
                <div>
                  <h2>Registered models</h2>
                  <p className="muted">{models.length} model artifact(s); imported files are quarantined.</p>
                </div>
              </div>
              {models.length === 0 ? (
                <div className="empty-state">No trained model files are registered yet.</div>
              ) : (
                <div className="model-record-list">
                  {models.map((model) => (
                    <article className="model-record" key={model.id}>
                      <div className="model-record-icon"><Cpu size={19} /></div>
                      <div className="model-record-main">
                        <div className="model-record-title">
                          <strong>{model.name}</strong><span>v{model.version}</span>
                          <span className="readiness-pill required">{model.readiness_status}</span>
                        </div>
                        <p>{model.description || model.architecture} · {model.task} · {formatBytes(model.file_size_bytes)}</p>
                        <small>{model.supported_domain} · {model.supported_inspection_methods.join(', ')}</small>
                      </div>
                      <button className="secondary-button" onClick={() => void checkModelReadiness(model)}>Check readiness</button>
                      <button
                        className="icon-button danger"
                        aria-label={`Delete ${model.name}`}
                        title="Delete model"
                        onClick={() => void removeModel(model)}
                      ><Trash2 size={16} /></button>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="panel model-library-section">
              <div className="section-heading">
                <div>
                  <h2>Import trained model</h2>
                  <p className="muted">PyTorch checkpoint files are hashed and quarantined; no deserialization occurs in the API.</p>
                </div>
              </div>
              <form onSubmit={(event) => void submitModel(event)}>
                <div className="form-field">
                  <label htmlFor="model-name">Model name</label>
                  <input id="model-name" required maxLength={100} value={modelForm.name} onChange={(event) => setModelForm({ ...modelForm, name: event.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="model-version">Version</label>
                  <input id="model-version" required maxLength={50} value={modelForm.version} onChange={(event) => setModelForm({ ...modelForm, version: event.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="model-description">Description</label>
                  <textarea id="model-description" maxLength={2000} value={modelForm.description} onChange={(event) => setModelForm({ ...modelForm, description: event.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="model-architecture">Architecture</label>
                  <input id="model-architecture" required maxLength={100} value={modelForm.architecture} onChange={(event) => setModelForm({ ...modelForm, architecture: event.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="model-task">Task</label>
                  <select id="model-task" value={modelForm.task} onChange={(event) => setModelForm({ ...modelForm, task: event.target.value as ModelTask })}>
                    <option value="detection">Object detection</option>
                    <option value="segmentation">Segmentation</option>
                  </select>
                </div>
                <div className="form-field">
                  <label htmlFor="model-domain">Domain</label>
                  <select
                    id="model-domain"
                    value={project?.domain ?? modelDomain}
                    disabled={Boolean(project)}
                    onChange={(event) => {
                      setModelDomain(event.target.value);
                      setModelForm({ ...modelForm, methodIds: [] });
                    }}
                  >
                    {domains.map((domain) => <option key={domain.id} value={domain.name}>{domain.name}</option>)}
                  </select>
                </div>
                <div className="form-field">
                  <span>Compatible inspections</span>
                  <div className="checkbox-list">
                    {(project
                      ? activeMethods
                      : allOptions.filter((option) => option.supported_domains.includes(modelDomain))
                    ).map((option) => (
                      <label key={option.id}>
                        <input
                          type="checkbox"
                          checked={modelForm.methodIds.includes(option.id)}
                          onChange={() => toggle(modelForm.methodIds, option.id, (methodIds) => setModelForm({ ...modelForm, methodIds }))}
                        />
                        {option.name}
                      </label>
                    ))}
                    {activeMethods.length === 0 && project && <small>Inspection methods are not loaded for this project.</small>}
                  </div>
                </div>
                <div className="form-field">
                  <label htmlFor="model-classes">Model classes (comma-separated)</label>
                  <input id="model-classes" value={modelForm.classes} onChange={(event) => setModelForm({ ...modelForm, classes: event.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="model-file">Checkpoint (.pt, max 512 MiB)</label>
                  <input id="model-file" type="file" accept=".pt" required onChange={(event) => setImportFile(event.target.files?.[0] ?? null)} />
                </div>
                <button className="primary-button" type="submit" disabled={working || !importFile}>
                  {working ? <LoaderCircle className="spin" size={16} /> : <FileUp size={16} />}
                  Import to quarantine
                </button>
              </form>
            </section>
          </div>
        </>
      )}

      {tab === 'datasets' && (
        <div className="dataset-workspace">
          <section className="panel model-library-section">
            <div className="section-heading">
              <div>
                <h2>Datasets</h2>
                <p className="muted">Organize images by domain and inspection task, then annotate and validate them.</p>
              </div>
              <button className="secondary-button" onClick={() => void loadDatasets()}>Refresh</button>
            </div>
            <div className="dataset-list">
              {datasets.map((dataset) => (
                <button
                  className={`dataset-list-item ${selectedDataset?.id === dataset.id ? 'active' : ''}`}
                  key={dataset.id}
                  onClick={() => selectDatasetRecord(dataset)}
                >
                  <Database size={17} />
                  <span><strong>{dataset.name}</strong><small>{dataset.domain} · {dataset.task} · {dataset.image_count ?? 0} images</small></span>
                </button>
              ))}
              {datasets.length === 0 && <div className="empty-state">No datasets created.</div>}
            </div>
            <form className="dataset-create-form" onSubmit={(event) => void createDataset(event)}>
              <h3><Plus size={16} /> Create dataset</h3>
              <div className="form-field">
                <label htmlFor="dataset-name">Name</label>
                <input id="dataset-name" required maxLength={100} value={datasetForm.name} onChange={(event) => setDatasetForm({ ...datasetForm, name: event.target.value })} />
              </div>
              <div className="form-field">
                <label htmlFor="dataset-description">Description</label>
                <textarea id="dataset-description" maxLength={2000} value={datasetForm.description} onChange={(event) => setDatasetForm({ ...datasetForm, description: event.target.value })} />
              </div>
              <div className="form-field">
                <label htmlFor="dataset-domain">Domain</label>
                <select
                  id="dataset-domain"
                  value={datasetForm.domain}
                  onChange={(event) => {
                    const nextDomain = domains.find((item) => item.name === event.target.value);
                    setDatasetForm({
                      ...datasetForm,
                      domain: event.target.value,
                      category: nextDomain?.categories[0]?.id ?? '',
                      methodIds: []
                    });
                  }}
                >
                  <option value="">Choose domain</option>
                  {domains.map((domain) => <option key={domain.id} value={domain.name}>{domain.name}</option>)}
                </select>
              </div>
              <div className="form-field">
                <label htmlFor="dataset-category">Inspection category</label>
                <select id="dataset-category" value={datasetForm.category} onChange={(event) => setDatasetForm({ ...datasetForm, category: event.target.value, methodIds: [] })}>
                  <option value="">Choose category</option>
                  {selectedDomain?.categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
                </select>
              </div>
              <div className="form-field">
                <label htmlFor="dataset-task">Task</label>
                <select id="dataset-task" value={datasetForm.task} onChange={(event) => setDatasetForm({ ...datasetForm, task: event.target.value as ModelTask })}>
                  <option value="detection">Object detection</option>
                  <option value="segmentation">Segmentation</option>
                  <option value="ocr">OCR</option>
                </select>
              </div>
              <div className="form-field">
                <span>Inspection methods</span>
                <div className="checkbox-list">
                  {getDatasetOptions(allOptions, selectedDomain, datasetForm.category).map((option) => (
                    <label key={option.id}>
                      <input type="checkbox" checked={datasetForm.methodIds.includes(option.id)} onChange={() => toggle(datasetForm.methodIds, option.id, (methodIds) => setDatasetForm({ ...datasetForm, methodIds }))} />
                      {option.name}
                    </label>
                  ))}
                </div>
              </div>
              <button className="primary-button" type="submit" disabled={working}><Plus size={16} /> Create dataset</button>
            </form>
          </section>

          <section className="panel model-library-section dataset-detail">
            {!selectedDataset ? (
              <div className="empty-state">Select a dataset or create one to begin.</div>
            ) : (
              <>
                <div className="section-heading">
                  <div>
                    <h2>{selectedDataset.name}</h2>
                    <p className="muted">{selectedDataset.domain} / {selectedDataset.inspection_category} · {selectedDataset.format}</p>
                  </div>
                  <div className="dataset-actions">
                    <button className="secondary-button" disabled={working} onClick={() => void validateSelectedDataset()}>Validate</button>
                    <button className="primary-button" disabled={working || !validation?.can_split} onClick={() => void createDatasetSplit()} title="Requires a successful dataset validation">
                      Create YOLO split
                    </button>
                    <button className="icon-button danger" title="Delete dataset" onClick={() => void removeDataset()}><Trash2 size={16} /></button>
                  </div>
                </div>
                <div className="dataset-metadata-row">
                  <label>
                    Dataset name
                    <input
                      value={selectedDataset.name}
                      maxLength={100}
                      onChange={(event) => setSelectedDataset({ ...selectedDataset, name: event.target.value })}
                    />
                  </label>
                  <label>
                    Description
                    <input
                      value={selectedDataset.description}
                      maxLength={2000}
                      onChange={(event) => setSelectedDataset({ ...selectedDataset, description: event.target.value })}
                    />
                  </label>
                  <button className="secondary-button" disabled={working || !selectedDataset.name.trim()} onClick={() => void saveDatasetDetails()}><Save size={15} /> Save details</button>
                </div>
                <div className="dataset-version-row">
                  <strong>Versions</strong>
                  {datasetVersions.length === 0
                    ? <span>No prepared versions</span>
                    : datasetVersions.map((version) => (
                      <span key={version.id}>
                        {version.name} · train {version.split_counts.train}, val {version.split_counts.val}, test {version.split_counts.test}
                      </span>
                    ))
                  }
                </div>

                <div className="dataset-upload-row">
                  <label className="upload-button">
                    <Upload size={16} />
                    Add images
                    <input type="file" accept="image/*" multiple onChange={(event) => setDatasetFiles(Array.from(event.target.files ?? []))} />
                  </label>
                  <span>{datasetFiles.length ? `${datasetFiles.length} file(s) selected` : 'JPG, PNG, BMP, TIFF · 20 MiB each'}</span>
                  <button className="secondary-button" disabled={working || datasetFiles.length === 0} onClick={() => void uploadImages()}>Upload selected</button>
                </div>

                <form className="dataset-class-form" onSubmit={(event) => void addDatasetClass(event)}>
                  <input aria-label="New class label" placeholder="Add class label" maxLength={100} value={className} onChange={(event) => setClassName(event.target.value)} />
                  <button className="secondary-button" disabled={working || !className.trim()}><Plus size={15} /> Add class</button>
                  <div className="class-chips">
                    {selectedDataset.classes.map((item) => <span key={item.id}>{item.id}: {item.name}</span>)}
                  </div>
                </form>

                {validation && (
                  <div className={`validation-panel ${validation.status === 'invalid' ? 'invalid' : 'valid'}`}>
                    <strong>{validation.status.replaceAll('_', ' ')} · {validation.annotated_images}/{validation.total_images} annotated</strong>
                    {[...validation.errors, ...validation.warnings].map((message, index) => <p key={`${index}-${message}`}>{message}</p>)}
                    {validation.status !== 'invalid' && <p>{Object.entries(validation.class_distribution).map(([id, count]) => `${selectedDataset.classes[Number(id)]?.name ?? id}: ${count}`).join(' · ')}</p>}
                  </div>
                )}

                <div className="annotation-workspace">
                  <div className="image-rail">
                    {datasetImages.map((image) => (
                      <button key={image.id} className={selectedImage?.id === image.id ? 'active' : ''} onClick={() => setSelectedImage(image)}>
                        <span className="image-status">{image.annotated ? <CheckCircle2 size={13} /> : <CircleHelp size={13} />}</span>
                        <strong>{image.original_filename}</strong>
                        <small>{image.width} × {image.height} · {image.annotation_count ?? 0} labels</small>
                      </button>
                    ))}
                    {datasetImages.length === 0 && <p className="muted">Upload images to start annotating.</p>}
                  </div>
                  <div className="annotation-editor">
                    {selectedImage && annotation ? (
                      <>
                        <div className="annotation-editor-heading">
                          <div><strong>{selectedImage.original_filename}</strong><small>Draw a box to annotate; coordinates are stored normalized.</small></div>
                          <button className="icon-button danger" title="Delete image" onClick={() => void deleteSelectedImage()}><Trash2 size={16} /></button>
                        </div>
                        <div
                          className="annotation-stage"
                          ref={annotationStage}
                          onPointerDown={startBox}
                          onPointerMove={moveBox}
                          onPointerUp={finishBox}
                        >
                          {imageUrl && <img src={imageUrl} alt={selectedImage.original_filename} draggable={false} />}
                          {annotation.annotations.map((item, index) => {
                            const box = item.bbox ?? polygonBounds(item.polygon ?? []);
                            return (
                              <div
                                className="annotation-box"
                                key={`${index}-${item.class_id}`}
                                style={{
                                  left: `${(box[0] - box[2] / 2) * 100}%`,
                                  top: `${(box[1] - box[3] / 2) * 100}%`,
                                  width: `${box[2] * 100}%`,
                                  height: `${box[3] * 100}%`
                                }}
                                title={selectedDataset.classes[item.class_id]?.name ?? `Class ${item.class_id}`}
                              ><span>{selectedDataset.classes[item.class_id]?.name ?? item.text ?? `Class ${item.class_id}`}</span></div>
                            );
                          })}
                          {draftBox && (
                            <div
                              className="annotation-box draft"
                              style={{
                                left: `${(draftBox[0] - draftBox[2] / 2) * 100}%`,
                                top: `${(draftBox[1] - draftBox[3] / 2) * 100}%`,
                                width: `${draftBox[2] * 100}%`,
                                height: `${draftBox[3] * 100}%`
                              }}
                            />
                          )}
                        </div>
                        <div className="annotation-controls">
                          <label>
                            Class
                            <select value={selectedClassId} onChange={(event) => setSelectedClassId(Number(event.target.value))} disabled={selectedDataset.classes.length === 0}>
                              {selectedDataset.classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                            </select>
                          </label>
                          {selectedDataset.task === 'ocr' && (
                            <label>Text<input value={ocrText} onChange={(event) => setOcrText(event.target.value)} placeholder="Recognized text" /></label>
                          )}
                          <label className="negative-example">
                            <input type="checkbox" checked={negativeExample} onChange={(event) => {
                              setNegativeExample(event.target.checked);
                              if (event.target.checked && annotation) setAnnotation({ ...annotation, annotations: [] });
                            }} />
                            Mark as verified negative example
                          </label>
                          <button className="secondary-button" disabled={annotation.annotations.length === 0} onClick={() => setAnnotation({ ...annotation, annotations: annotation.annotations.slice(0, -1) })}>Undo last box</button>
                          <button className="primary-button" disabled={working || selectedDataset.classes.length === 0} onClick={() => void saveAnnotations()}><Save size={15} /> Save labels</button>
                        </div>
                      </>
                    ) : (
                      <div className="empty-state">Choose an image and add at least one class label.</div>
                    )}
                  </div>
                </div>
              </>
            )}
          </section>
        </div>
      )}

      {tab === 'training' && (
        <div className="training-grid">
          <section className="panel model-library-section">
            <h2>Training readiness</h2>
            {trainingReadiness ? (
              <>
                <div className="training-status">
                  <span className={`readiness-pill ${trainingReadiness.training_jobs_enabled ? 'available' : 'required'}`}>
                    {trainingReadiness.training_jobs_enabled ? 'Ready' : 'Not Configured'}
                  </span>
                  <span>{trainingReadiness.status}</span>
                </div>
                <p className="muted">{trainingReadiness.detail}</p>
                <p className="inline-warning"><AlertTriangle size={15} /> {trainingReadiness.reason}</p>
              </>
            ) : <p className="muted">Readiness is unavailable.</p>}
            <button className="primary-button" disabled title="A production-isolated training worker is not configured.">
              <ScanLine size={16} /> Start training (unavailable)
            </button>
          </section>
          <section className="panel model-library-section">
            <h2>Training job history</h2>
            {trainingJobs.length === 0 ? (
              <div className="empty-state">No training jobs have been run.</div>
            ) : (
              <div className="model-record-list">
                {trainingJobs.map((job, index) => (
                  <article className="model-record" key={String(job.id ?? index)}>
                    <div className="model-record-icon"><ScanLine size={18} /></div>
                    <div className="model-record-main">
                      <strong>{String(job.name ?? job.id ?? 'Training job')}</strong>
                      <p>{String(job.status ?? 'Status unavailable')} · {String(job.created_at ?? '')}</p>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );

  async function removeModel(model: ModelRecord) {
    if (!window.confirm(`Delete model "${model.name}"?`)) return;
    try {
      await modelLibraryService.deleteModel(model.id);
      await loadModelsAndRegistry();
      setNotice({ kind: 'success', text: 'Model removed from the registry.' });
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, 'Unable to delete model.') });
    }
  }

}

function domainsById(domains: InspectionDomain[], name: string) {
  return domains.find((item) => item.name === name || item.id === name);
}

function getDatasetOptions(
  options: InspectionOption[],
  domain: InspectionDomain | null | undefined,
  category: string
): InspectionOption[] {
  if (!domain || !category) return [];
  return options.filter((option) =>
    option.supported_domains.includes(domain.name)
    && option.supported_categories.includes(category)
  );
}

function toggle(values: string[], value: string, update: (next: string[]) => void) {
  update(values.includes(value)
    ? values.filter((item) => item !== value)
    : [...values, value]);
}

function polygonBounds(polygon: number[]): number[] {
  const xs = polygon.filter((_, index) => index % 2 === 0);
  const ys = polygon.filter((_, index) => index % 2 === 1);
  if (!xs.length || !ys.length) return [0, 0, 0, 0];
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  return [(minX + maxX) / 2, (minY + maxY) / 2, maxX - minX, maxY - minY];
}

export default ModelLibrary;
