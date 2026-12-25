// The arithmetic behind the tools in learn/teraflops. Speeds come from training/runs/h100-probes.json.

/** Two operations for each weight and pass. Frozen weights skip the pass that finds their own slopes. */
export const OPS = { lora: 4, full: 6 } as const;
export type Method = keyof typeof OPS;

/** Peak: teraflops in bf16 without sparsity. Bandwidth: TB a second. Price: Modal, October 2026, with 8 CPU cores and 32 GiB. */
export const GPUS = [
	{ id: 'h100', name: 'NVIDIA H100', peak: 989, bandwidth: 3.35, hour: 4.58 },
	{ id: 'a100', name: 'NVIDIA A100, 80 GB', peak: 312, bandwidth: 2.04, hour: 3.13 },
	{ id: 'l40s', name: 'NVIDIA L40S', peak: 362, bandwidth: 0.864, hour: 2.58 },
];

/** Billions of operations for one token. `weights` is in billions. */
export const perToken = (weights: number, method: Method) => weights * OPS[method];
export const teraflops = (tokensPerSecond: number, weights: number, method: Method) => (tokensPerSecond * perToken(weights, method)) / 1000;
export const dollarsPerMillion = (tokensPerSecond: number, hour: number) => (hour / 3600 / tokensPerSecond) * 1e6;

/** Roofline: the most teraflops that memory and arithmetic allow for a kernel that does `intensity` operations on each byte. */
export const roof = (intensity: number, gpu = GPUS[0]) => Math.min(gpu.peak, intensity * gpu.bandwidth);
/** Operations for each byte when a table of m rows and k columns meets one of k rows and n columns, in bf16, read and written once. */
export const intensity = (m: number, k: number, n: number) => (2 * m * k * n) / (2 * (m * k + k * n + m * n));
