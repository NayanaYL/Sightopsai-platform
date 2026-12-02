
export interface ProjectCreate {
  name: string;
  description?: string;
  domain?: string;
  inspection_type?: string;
}


export interface ProjectUpdate {
  name?: string;
  description?: string;
  domain?: string;
  inspection_type?: string;
}

export type InspectionParameterValue =
  | string
  | number
  | boolean
  | null
  | string[];

export interface InspectionMethodConfiguration {
  method_id: string;
  name: string;
  parameters: Record<string, InspectionParameterValue>;
  implementation_status: string;
  execution_ready: boolean;
  readiness_note: string;
}

export interface SavedInspectionConfiguration {
  domain: string;
  category: string;
  methods: InspectionMethodConfiguration[];
  archived_methods?: InspectionMethodConfiguration[];
  updated_at: string;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  domain: string;
  inspection_type: string;
  status: string;
  created_at: string;
  updated_at: string;
  inspection_category?: string;
  inspection_methods?: string[];
  inspection_configurations?: SavedInspectionConfiguration[];
  configuration_status?: string;
}

export interface DomainCategory {
  id: string;
  name: string;
  description: string;
  primary_group?: string;
}

export interface InspectionDomain {
  id: string;
  name: string;
  description: string;
  categories: DomainCategory[];
}

export interface InspectionConfigurationField {
  key: string;
  label: string;
  type: 'text' | 'number' | 'integer' | 'boolean' | 'select' | 'multiselect';
  default: InspectionParameterValue;
  required: boolean;
  options?: string[];
  minimum?: number;
  maximum?: number;
  help_text?: string;
}

export interface InspectionOption {
  id: string;
  name: string;
  description: string;
  supported_domains: string[];
  supported_categories: string[];
  supported_engines: string[];
  configuration_schema: InspectionConfigurationField[];
  required_hardware: string[];
  implementation_status: string;
  execution_ready: boolean;
  readiness_note: string;
}

export interface ProjectInspectionConfigurations {
  project_id: string;
  domain: string;
  inspection_category: string;
  inspection_methods: string[];
  inspection_type: string;
  configuration_status: string;
  configurations: SavedInspectionConfiguration[];
}

export interface InspectionConfigurationSave {
  domain: string;
  category: string;
  methods: Array<{
    method_id: string;
    parameters: Record<string, InspectionParameterValue>;
  }>;
}
