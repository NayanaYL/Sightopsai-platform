import api from './api';
import type {
  DatasetAnnotation,
  DatasetImage,
  DatasetRecord,
  DatasetValidation,
  DatasetVersion,
  EngineRegistry,
  ImageAnnotationRecord,
  ModelRecord,
  ModelReadiness,
  ModelTask,
  ProjectModelConfiguration,
  TrainingReadiness
} from '../types/modelLibrary';

const root = '/model-library';

export const modelLibraryService = {
  async getRegistry(domain?: string, category?: string, methodIds?: string[]) {
    const response = await api.get<EngineRegistry>(`${root}/registry`, {
      params: {
        domain,
        category,
        method_ids: methodIds?.join(',')
      }
    });
    return response.data;
  },

  async getModels(domain?: string, methodId?: string) {
    const response = await api.get<ModelRecord[]>(`${root}/models`, {
      params: { domain, method_id: methodId }
    });
    return response.data;
  },

  async importModel(metadata: Record<string, unknown>, file: File) {
    const form = new FormData();
    form.append('metadata', JSON.stringify(metadata));
    form.append('file', file);
    const response = await api.post<ModelRecord>(`${root}/models/import`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000
    });
    return response.data;
  },

  async getModelReadiness(modelId: string) {
    const response = await api.get<ModelReadiness>(`${root}/models/${modelId}/readiness`);
    return response.data;
  },

  async deleteModel(modelId: string) {
    await api.delete(`${root}/models/${modelId}`);
  },

  async getProjectConfiguration(projectId: string) {
    const response = await api.get<ProjectModelConfiguration>(
      `${root}/projects/${projectId}/configuration`
    );
    return response.data;
  },

  async saveProjectConfiguration(
    projectId: string,
    methods: Array<{
      inspection_method_id: string;
      engine_ids: string[];
      model_ids: string[];
      parameters: Record<string, unknown>;
      decision_strategy: string;
      primary_engine_id: string | null;
    }>
  ) {
    const response = await api.put<ProjectModelConfiguration>(
      `${root}/projects/${projectId}/configuration`,
      { methods }
    );
    return response.data;
  },

  async getDatasets(domain?: string) {
    const response = await api.get<DatasetRecord[]>(`${root}/datasets`, {
      params: { domain }
    });
    return response.data;
  },

  async createDataset(data: {
    name: string;
    description: string;
    version: string;
    domain: string;
    inspection_category: string;
    inspection_methods: string[];
    task: ModelTask;
    format: 'yolo' | 'ocr_json';
  }) {
    const response = await api.post<DatasetRecord>(`${root}/datasets`, data);
    return response.data;
  },

  async getDataset(datasetId: string) {
    const response = await api.get<DatasetRecord>(`${root}/datasets/${datasetId}`);
    return response.data;
  },

  async updateDataset(datasetId: string, data: { name: string; description: string; version: string }) {
    const response = await api.patch<DatasetRecord>(`${root}/datasets/${datasetId}`, data);
    return response.data;
  },

  async deleteDataset(datasetId: string) {
    await api.delete(`${root}/datasets/${datasetId}`);
  },

  async getImages(datasetId: string) {
    const response = await api.get<DatasetImage[]>(
      `${root}/datasets/${datasetId}/images`
    );
    return response.data;
  },

  async uploadImages(datasetId: string, files: File[]) {
    const form = new FormData();
    files.forEach((file) => form.append('files', file));
    const response = await api.post<DatasetImage[]>(
      `${root}/datasets/${datasetId}/images`,
      form,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 120000
      }
    );
    return response.data;
  },

  async getImageUrl(datasetId: string, imageId: string) {
    const response = await api.get<Blob>(
      `${root}/datasets/${datasetId}/images/${imageId}/file`,
      { responseType: 'blob' }
    );
    return URL.createObjectURL(response.data);
  },

  async getImageAnnotations(datasetId: string, imageId: string) {
    const response = await api.get<ImageAnnotationRecord>(
      `${root}/datasets/${datasetId}/images/${imageId}/annotations`
    );
    return response.data;
  },

  async saveImageAnnotations(
    datasetId: string,
    imageId: string,
    task: ModelTask,
    annotations: DatasetAnnotation[],
    negativeExample: boolean
  ) {
    const response = await api.put<ImageAnnotationRecord>(
      `${root}/datasets/${datasetId}/images/${imageId}/annotations`,
      {
        task,
        negative_example: negativeExample,
        annotations
      }
    );
    return response.data;
  },

  async addClass(datasetId: string, name: string) {
    const response = await api.post(`${root}/datasets/${datasetId}/classes`, { name });
    return response.data;
  },

  async deleteImage(datasetId: string, imageId: string) {
    await api.delete(`${root}/datasets/${datasetId}/images/${imageId}`);
  },

  async validateDataset(datasetId: string) {
    const response = await api.post<DatasetValidation>(
      `${root}/datasets/${datasetId}/validate`
    );
    return response.data;
  },

  async splitDataset(datasetId: string, versionName?: string) {
    const response = await api.post<DatasetVersion>(
      `${root}/datasets/${datasetId}/split`,
      { version_name: versionName }
    );
    return response.data;
  },

  async getDatasetVersions(datasetId: string) {
    const response = await api.get<DatasetVersion[]>(
      `${root}/datasets/${datasetId}/versions`
    );
    return response.data;
  },

  async getTrainingReadiness() {
    const response = await api.get<TrainingReadiness>(`${root}/training-readiness`);
    return response.data;
  },

  async getTrainingJobs() {
    const response = await api.get<Record<string, unknown>[]>(
      `${root}/training-jobs`
    );
    return response.data;
  }
};

export default modelLibraryService;
