/** Canonical encoding for synthetic data only. It is not a signature or MRV. */
export function canonicalDemoPayload(timestamp: string, device: string, energy: number, heat: number): string {
  const rounded = (value: number) => {
    if (!Number.isFinite(value)) throw new Error('Invalid demo measurement');
    return (Math.round(value * 1000) / 1000).toFixed(3);
  };
  return JSON.stringify(['terra-demo-v1', 'simulation', timestamp, device, rounded(energy), rounded(heat)]);
}
