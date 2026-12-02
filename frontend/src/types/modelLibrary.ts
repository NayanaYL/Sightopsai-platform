export type ModelTask = 'detection' | 'segmentation' | 'ocr';

export interface ModelRecord {
  id: string;
  name: string;
  version: string;
  description: string;
  architecture: string;
  task: ModelTask;
  supported_domain: string;
  supported_inspection_methods: string[];
  supported_classes: string[];
  source: string;
  format: string;
  original_filename: string;
  file_size_bytes: number;
  sha256: string;
  trust_status: string;
  initialization_status: string;
  readiness_status: string;
  execution_ready: boolean;
  created_at: string;
}

export interface ModelReadiness {
  model_id: string;
  dependency_status: Record<string, boolean>;
  file_integrity: {
    exists: boolean;
    sha256_matches: boolean;
  };
  initialization_status: string;
  execution_ready: boolean;
  detail: string;
}

export interface EngineRecord {
  id: string;
  name: string;
  category: string;
  dependencies: string[];
  compatible_methods: Array<{
    id: string;
    name: string;
    domains: string[];
    categories: string[];
  }>;
  dependencies_available: boolean;
  processing_devices: string[];
  status: string;
  execution_ready: boolean;
  detail: string;
}

export interface EngineRegistry {
  engines: EngineRecord[];
  devices: {
    cpu_available: boolean;
    cpu_count: number;
    cuda_available: boolean;
  };
}

export interface ProjectModelMethod {
  inspection_method_id: string;
  engine_ids: string[];
  model_ids: string[];
  parameters: Record<string, unknown>;
  decision_strategy: string;
  primary_engine_id: string | null;
  readiness_status: string;
  execution_ready: boolean;
}

export interface ProjectModelConfiguration {
  project_id: string;
  domain: string;
  inspection_category: string;
  inspection_methods: string[];
  configuration: {
    methods: ProjectModelMethod[];
    readiness_status: string;
    execution_ready: boolean;
    updated_at?: string;
  };
}

export interface DatasetClass {
  id: number;
  name: string;
}

export interface DatasetRecord {
  id: string;
  name: string;
  description: string;
  version: string;
  domain: string;
  inspection_category: string;
  inspection_methods: string[];
  task: ModelTask;
  format: 'yolo' | 'ocr_json';
  classes: DatasetClass[];
  created_at: string;
  updated_at: string;
  latest_version_id: string | null;
  image_count?: number;
  annotated_count?: number;
}

export interface DatasetImage {
  id: string;
  dataset_id: string;
  original_filename: string;
  extension: string;
  content_type: string;
  file_size_bytes: number;
  sha256: string;
  width: number;
  height: number;
  annotated: boolean;
  negative_example: boolean;
  annotation_count?: number;
}

export interface DatasetAnnotation {
  class_id: number;
  bbox?: number[] | null;
  polygon?: number[] | null;
  text?: string | null;
}

export interface ImageAnnotationRecord {
  dataset_id: string;
  image_id: string;
  task: ModelTask;
  negative_example: boolean;
  annotations: DatasetAnnotation[];
}

export interface DatasetValidation {
  dataset_id: string;
  status: string;
  can_split: boolean;
  task: ModelTask;
  total_images: number;
  annotated_images: number;
  unannotated_images: number;
  class_count: number;
  class_distribution: Record<string, number>;
  invalid_annotations: number;
  missing_annotations: number;
  duplicate_images: number;
  errors: string[];
  warnings: string[];
}

export interface DatasetVersion {
  id: string;
  dataset_id: string;
  name: string;
  format: string;
  task: ModelTask;
  split_counts: Record<string, number>;
  data_yaml_ref: string;
  created_at: string;
}

export interface TrainingReadiness {
  available: boolean;
  status: string;
  detail: string;
  training_jobs_enabled: boolean;
  reason: string;
}
