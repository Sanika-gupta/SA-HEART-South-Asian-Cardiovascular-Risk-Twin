const API_BASE = '/api';

export interface PatientInput {
  age: number;
  sex: number;
  sbp: number;
  dbp: number;
  bmi: number;
  smoking: number;
  diabetes: number;
  total_cholesterol?: number;
  hdl?: number;
}

export interface ScoreResult {
  patient: PatientInput;
  models: Record<string, ModelResult>;
  primary_risk: number;
  primary_band: string;
  primary_model: string;
}

export interface ModelResult {
  risk_10yr?: number;
  risk_prevalent?: number;
  risk_percent: string;
  risk_band: string;
  description: string;
  reverse_causation: boolean;
}

export interface InterventionDetail {
  name: string;
  description: string;
  hr?: number;
  reference: string;
  detail: string;
}

export interface WhatIfEngineResult {
  baseline_risk: number;
  projected_risk: number;
  risk_reduction_pct: number;
  ci_low?: number;
  ci_high?: number;
  baseline_band: string;
  projected_band: string;
  interventions: InterventionDetail[];
  error?: string;
}

export interface WhatIfResult {
  who_hr_engine?: WhatIfEngineResult;
  nhanes_cox_engine?: WhatIfEngineResult;
}

async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(API_BASE + url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`API error ${resp.status}: ${text}`);
  }
  return resp.json();
}

export const api = {
  health: () => fetchJSON<{ status: string; models_loaded: boolean }>('/health'),

  score: (patient: PatientInput) =>
    fetchJSON<ScoreResult>('/score', {
      method: 'POST',
      body: JSON.stringify(patient),
    }),

  whatif: (patient: PatientInput, interventions: string[], params: Record<string, number> = {}) =>
    fetchJSON<WhatIfResult>('/whatif', {
      method: 'POST',
      body: JSON.stringify({ patient, interventions, ...params }),
    }),

  whoChart: (age: number, sex: string, sbp: number, smoking: boolean, bmi: number = 25) =>
    fetchJSON<{ risk_10yr: number; risk_percent: string; risk_band: string; bmi: number; source: string }>(
      `/who/${age}/${sex}/${sbp}/${smoking}?bmi=${bmi}`
    ),

  genetics: () => fetchJSON<Record<string, unknown>>('/genetics'),

  comparison: () => fetchJSON<Record<string, unknown>>('/comparison'),
};
