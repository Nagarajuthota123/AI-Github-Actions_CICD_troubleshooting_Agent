export interface LLMProviderInfo {
  id: string;
  label: string;
  env_key_name: string | null;
  requires_api_key: boolean;
  api_key_configured: boolean;
  supports_base_url: boolean;
  default_base_url: string;
  default_model: string;
  suggested_models: string[];
}

export interface ActiveLLMConfig {
  provider: string;
  model: string;
  base_url: string | null;
  temperature: number;
  max_tokens: number;
}

export interface LLMSettingsResponse {
  active: ActiveLLMConfig;
  providers: LLMProviderInfo[];
  persisted_in_db: boolean;
}

export interface LLMSettingsUpdateRequest {
  provider: string;
  model: string;
  base_url?: string | null;
  temperature: number;
  max_tokens: number;
}

export interface LLMTestRequest {
  provider?: string;
  model?: string;
  base_url?: string | null;
  temperature?: number;
  max_tokens?: number;
}

export interface LLMTestResponse {
  ok: boolean;
  provider: string;
  model: string;
  message: string;
}
