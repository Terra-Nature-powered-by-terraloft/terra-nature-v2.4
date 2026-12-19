/**
 * Core TypeScript type definitions for Terra Nature metrics and data export
 */

export interface MetricSample {
  /** Timestamp in ISO 8601 format */
  timestamp: string;
  /** Device identifier */
  device_id: string;
  /** Explicit provenance for synthetic samples; absent is not verified. */
  data_origin?: 'simulation';
  /** Energy consumption in kWh */
  energy_kWh: number;
  /** Heat generation in kWh */
  heat_kWh: number;
  /** Power consumption in kW (derived with perturbation) */
  Pel_kW: number;
}

export interface JsonlRecord {
  /** Timestamp in ISO 8601 format */
  ts: string;
  /** Device identifier */
  device: string;
  /** Energy consumption in kWh */
  energy_kWh: number;
  /** Heat generation in kWh */
  heat_kWh: number;
  /** Synthetic-record provenance and hash scheme, not industrial MRV. */
  data_origin: 'simulation';
  hash_scheme: 'terra-demo-v1';
  /** SHA-256 of the canonical synthetic payload */
  proof_id: string;
}

export type ExportFormat = 'csv' | 'jsonl';

export interface ExportRequest {
  format: ExportFormat;
  minutes: number;
}

export interface MetricsHookState {
  data: MetricSample | null;
  connected: boolean;
  error: string | null;
  disconnect: () => void;
}