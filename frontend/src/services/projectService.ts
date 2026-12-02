
import api from './api';

import type {
  InspectionConfigurationSave,
  InspectionDomain,
  InspectionOption,
  Project,
  ProjectCreate,
  ProjectInspectionConfigurations,
  ProjectUpdate
} from '../types/project';


export const projectService = {

  async getAll(): Promise<Project[]> {

    const response =
      await api.get<Project[]>('/projects/');

    return response.data;
  },


  async create(
    data: ProjectCreate
  ): Promise<Project> {

    const response =
      await api.post<Project>('/projects/', data);

    return response.data;
  },


  async getById(
    projectId: string
  ): Promise<Project> {

    const response =
      await api.get<Project>(
        `/projects/${projectId}`
      );

    return response.data;
  },


  async update(
    projectId: string,
    data: ProjectUpdate
  ): Promise<Project> {

    const response =
      await api.patch<Project>(
        `/projects/${projectId}`,
        data
      );

    return response.data;
  },

  async getDomains(): Promise<InspectionDomain[]> {
    const response = await api.get<InspectionDomain[]>(
      '/inspection-registry/domains'
    );
    return response.data;
  },

  async getInspectionOptions(
    domainId: string,
    category?: string
  ): Promise<InspectionOption[]> {
    const response = await api.get<InspectionOption[]>(
      `/inspection-registry/domains/${encodeURIComponent(domainId)}/inspections`,
      { params: category ? { category } : undefined }
    );
    return response.data;
  },

  async getInspectionConfigurations(
    projectId: string
  ): Promise<ProjectInspectionConfigurations> {
    const response = await api.get<ProjectInspectionConfigurations>(
      `/projects/${projectId}/inspection-configurations`
    );
    return response.data;
  },

  async validateInspectionConfiguration(
    projectId: string,
    configuration: InspectionConfigurationSave
  ): Promise<{ valid: boolean; errors: string[] }> {
    const response = await api.post<{ valid: boolean; errors: string[] }>(
      `/projects/${projectId}/inspection-configurations/validate`,
      configuration
    );
    return response.data;
  },

  async saveInspectionConfiguration(
    projectId: string,
    configuration: InspectionConfigurationSave
  ): Promise<ProjectInspectionConfigurations> {
    const response = await api.put<ProjectInspectionConfigurations>(
      `/projects/${projectId}/inspection-configurations`,
      configuration
    );
    return response.data;
  },

  async remove(
    projectId: string
  ): Promise<void> {

    await api.delete(
      `/projects/${projectId}`
    );
  }

};


export default projectService;
