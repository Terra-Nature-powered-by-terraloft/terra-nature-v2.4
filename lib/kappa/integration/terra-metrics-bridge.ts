/**
 * Context for the unverified dashboard demo. No real CO2 or plant efficiency claim.
 */
import type { MetricSample } from '@/lib/types';

export interface TerrametricContext {
  current_energy_kWh: number;
  current_heat_kWh: number;
  current_power_kW: number;
  daily_energy_total: number;
  daily_heat_total: number;
  co2_compensation_kg: number;
  efficiency_percent: number;
  device_id: string;
  timestamp: string;
  status: 'healthy' | 'degraded' | 'error';
}

export interface MetricTrend {
  metric: 'energy' | 'heat' | 'power' | 'co2';
  current: number;
  average: number;
  trend: 'increasing' | 'stable' | 'decreasing';
  // A relative change from a zero baseline is undefined, never Infinity or zero.
  change_percent: number | null;
}

function validMetric(metric: MetricSample | null): metric is MetricSample {
  return !!metric && [metric.energy_kWh, metric.heat_kWh, metric.Pel_kW]
    .every(value => Number.isFinite(value) && value >= 0)
    && typeof metric.device_id === 'string' && metric.device_id.trim().length > 0
    && typeof metric.timestamp === 'string' && Number.isFinite(Date.parse(metric.timestamp));
}
const round = (value: number) => Number(value.toFixed(2));
const average = (history: MetricSample[], getter: (m: MetricSample) => number) =>
  history.reduce((sum, m) => sum + getter(m) / history.length, 0);

export function extractMetricContext(metric: MetricSample | null): Partial<TerrametricContext> {
  if (!validMetric(metric)) return { status: 'error' };
  const efficiency = metric.energy_kWh > 0 ? (metric.heat_kWh / metric.energy_kWh) * 100 : NaN;
  if (metric.energy_kWh > 0 && !Number.isFinite(efficiency)) return { status: 'error' };
  return {
    current_energy_kWh: metric.energy_kWh,
    current_heat_kWh: metric.heat_kWh,
    current_power_kW: metric.Pel_kW,
    // Legacy property name. Demo arithmetic, not avoided emissions.
    co2_compensation_kg: round(metric.energy_kWh * 0.4),
    ...(Number.isFinite(efficiency) ? { efficiency_percent: round(efficiency) } : {}),
    device_id: metric.device_id,
    timestamp: metric.timestamp,
    status: metric.energy_kWh === 0 || efficiency > 100 ? 'degraded' : 'healthy',
  };
}

export function formatMetricContextForKappa(metric: MetricSample | null): string {
  const ctx = extractMetricContext(metric);
  if (ctx.status === 'error') return 'Keine gültigen aktuellen Metriken verfügbar';
  return [
    `Terra Nature Demo-Metriken (${ctx.timestamp}); Herkunft nicht als reale Messung verifiziert:`,
    `- Stromverbrauch: ${ctx.current_energy_kWh} kWh`,
    `- Wärmeerzeugung: ${ctx.current_heat_kWh} kWh`,
    `- Leistung: ${ctx.current_power_kW} kW`,
    `- Demo-Verhältnis Wärme/Strom: ${ctx.efficiency_percent === undefined ? 'nicht bestimmbar' : ctx.efficiency_percent + '%'}`,
    `- Rechnerischer CO₂-Demowert (kein MRV-Nachweis): ${ctx.co2_compensation_kg} kg`,
    `- Gerät: ${ctx.device_id}`,
  ].join('\n');
}

export function detectMetricTrends(current: MetricSample | null, history: MetricSample[]): MetricTrend[] {
  if (!validMetric(current) || !history.length || !history.every(validMetric)
      || history.some(m => m.device_id !== current.device_id)) return [];
  const metrics: [MetricTrend['metric'], (m: MetricSample) => number][] = [
    ['energy', m => m.energy_kWh], ['heat', m => m.heat_kWh],
    ['power', m => m.Pel_kW], ['co2', m => m.energy_kWh * 0.4],
  ];
  return metrics.flatMap(([metric, getter]): MetricTrend[] => {
    const value = getter(current), avg = average(history, getter);
    if (!Number.isFinite(avg)) return [];
    const change = avg === 0 ? NaN : ((value - avg) / avg) * 100;
    return [{
      metric, current: value, average: avg,
      trend: value === avg ? 'stable' : value > avg ? 'increasing' : 'decreasing',
      change_percent: Number.isFinite(change) ? change : null,
    }];
  });
}

export function checkMetricAnomalies(metric: MetricSample, history: MetricSample[]): string[] {
  if (!validMetric(metric) || !history.every(validMetric)
      || history.some(m => m.device_id !== metric.device_id)) return ['Ungültige oder nicht vergleichbare Demo-Metriken'];
  const anomalies: string[] = [];
  if (history.length >= 2 && metric.Pel_kW > average(history, m => m.Pel_kW) * 1.5)
    anomalies.push('Leistungsverbrauch über 150% des Demo-Durchschnitts');
  if (metric.heat_kWh === 0 && history.some(m => m.heat_kWh > 0))
    anomalies.push('Wärmeerzeugung liegt bei null');
  if (metric.energy_kWh === 0) anomalies.push('Keine Stromzufuhr erkannt; Verhältnis nicht bestimmbar');
  else if (metric.heat_kWh > metric.energy_kWh)
    anomalies.push('Demo-Verhältnis Wärme/Strom über 100%; Systemgrenzen prüfen');
  return anomalies;
}

export function generateMetricStatement(metric: MetricSample, context: string = ''): string {
  const ctx = extractMetricContext(metric);
  if (ctx.status === 'error') return 'SIMULATION / ungültige Daten: keine Aussage ableitbar.';
  const ratio = ctx.efficiency_percent === undefined ? 'nicht bestimmbar' : ctx.efficiency_percent.toFixed(1) + '%';
  return `SIMULATION / unbestätigte Daten: ${ctx.current_heat_kWh} kWh Wärme bei ${ctx.current_energy_kWh} kWh Stromverbrauch; Demo-Verhältnis ${ratio}.`
    + (context ? ` Im Kontext: ${context}` : '');
}

export function recommendExpertMode(metric: MetricSample | null): string {
  const ctx = extractMetricContext(metric);
  if (!validMetric(metric) || ctx.status === 'error' || ctx.efficiency_percent === undefined) return 'default';
  if (ctx.efficiency_percent > 80) return 'cto';
  if (metric.energy_kWh > 100) return 'industrial';
  return 'mrv';
}
