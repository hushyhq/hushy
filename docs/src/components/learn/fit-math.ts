// The arithmetic behind the tools in learn/memory, learn/faster-training and learn/faster-answers.
// The page uses it for the first drawing and the browser uses it again when a control changes.

/** One group of 64 weights: Qwen3-0.6B (Apache-2.0), layer 10, q_proj, row 0, columns 0 to 63, as stored in bf16. */
export const WEIGHTS = [
	-0.015625, 0.004180908203125, -0.018798828125, -0.003509521484375, -0.031982421875, 0.00933837890625,
	0.0142822265625, 0.0272216796875, -0.01055908203125, 0.010498046875, 0.064453125, -0.0157470703125,
	0.01043701171875, -0.00457763671875, 0.01483154296875, -0.0135498046875, -0.017578125, 0.03125,
	0.0003509521484375, -0.01055908203125, 0.032470703125, 0.0091552734375, -0.0074462890625, 0.00135040283203125,
	0.00299072265625, 0.0223388671875, -0.016845703125, 0.045166015625, -0.01141357421875, -0.039306640625,
	-0.010986328125, -0.025390625, 0.00909423828125, -0.0179443359375, 0.052734375, 0.0087890625, 0.00872802734375,
	0.004852294921875, -0.0908203125, -0.046630859375, 0.0098876953125, -0.02392578125, 0.0011138916015625,
	0.02099609375, 0.049560546875, -0.0037841796875, 0.0213623046875, 0.0004558563232421875, 0.00127410888671875,
	-0.0194091796875, 0.01190185546875, 0.031982421875, -0.037841796875, -0.0177001953125, 0.0026397705078125,
	0.00244140625, -0.018310546875, -0.0140380859375, 0.00823974609375, 0.045654296875, -0.0172119140625,
	0.033203125, 0.0126953125, -0.0439453125,
];
export const BITS = [2, 3, 4, 5, 6, 8];
/** Weights in the text part of Qwen3.5-4B. */
export const WEIGHTS_4B = 4.21e9;

/** Rounds one group to 2^bits evenly spaced levels between its lowest and highest weight. */
export function roundGroup(weights: number[], bits: number) {
	const low = Math.min(...weights), high = Math.max(...weights);
	const step = (high - low) / (2 ** bits - 1);
	const codes = weights.map((w) => Math.round((w - low) / step));
	const stored = codes.map((c) => low + c * step);
	const rms = (v: number[]) => Math.sqrt(v.reduce((sum, x) => sum + x * x, 0) / v.length);
	return { low, high, step, codes, stored, error: rms(stored.map((s, i) => s - weights[i])) / rms(weights) };
}
/** File size in bytes. Each group of 64 also keeps two 16-bit numbers, which adds half a bit to every weight. */
export const fileBytes = (weights: number, bits: number) => (weights * (bits + 32 / 64)) / 8;

export type Method = 'full' | 'lora' | 'qlora';
export const MODELS = [
	{ id: '0.6B', name: 'Qwen3-0.6B', weights: 0.596e9, layers: 28, width: 1024, vocab: 151936 },
	{ id: '2B', name: 'Qwen3.5-2B', weights: 1.88e9, layers: 24, width: 2048, vocab: 248320 },
	{ id: '4B', name: 'Qwen3.5-4B', weights: WEIGHTS_4B, layers: 32, width: 2560, vocab: 248320 },
	{ id: '8B', name: 'Qwen3-8B', weights: 8.19e9, layers: 36, width: 4096, vocab: 151936 },
];
export const TOKENS = [256, 512, 1024, 2048, 4096, 8192, 10240, 16384, 32768];
export const CARDS = [8, 12, 16, 24, 48, 80];
const GIB = 2 ** 30;
/** Bytes for each token, layer and unit of width, fitted to our four H100 peaks for the 4B. */
const KEPT = 75, RECOMPUTED = 9;

/** A rough training peak in GB of 2^30 bytes. LoRA is rank 32 on every large layer. */
export function trainingMemory(model: (typeof MODELS)[number], method: Method, tokens: number, recompute: boolean) {
	const size = model.layers * model.width;
	const table = model.vocab * model.width;
	const trained = method === 'full' ? model.weights : 744 * size;
	const frozen = method === 'full' ? 0
		: method === 'lora' ? model.weights * 2
		: ((model.weights - table) * 4.5) / 8 + table * 4;
	const parts = {
		frozen: frozen / GIB,
		trained: (trained * 16) / GIB,
		kept: (tokens * size * (recompute ? RECOMPUTED : KEPT)) / GIB,
		scores: (Math.min(tokens, 1024) * model.vocab * 12) / GIB,
	};
	const total = parts.frozen + parts.trained + parts.kept + parts.scores;
	return { parts, total, card: CARDS.find((c) => c * 0.9 >= total) };
}

/** Sixteen made-up rows, in tokens. */
export const ROWS = [220, 1800, 340, 610, 950, 180, 2400, 520, 410, 1300, 260, 700, 3000, 480, 570, 1000];
export type Layout = 'pad' | 'sort' | 'pack';
const PACK = 4096, PER_BATCH = 4;
/** Each lane is one line on the GPU: the rows in it, and the width it takes. */
export function layOut(rows: number[], layout: Layout) {
	const items = rows.map((tokens, i) => ({ id: i + 1, tokens }));
	const batches: { width: number; lanes: (typeof items)[] }[] = [];
	if (layout === 'pack') {
		const lanes: (typeof items)[] = [];
		for (const item of items) {
			const lane = lanes.find((l) => l.reduce((n, r) => n + r.tokens, item.tokens) <= PACK);
			if (lane) lane.push(item); else lanes.push([item]);
		}
		for (const lane of lanes) batches.push({ width: PACK, lanes: [lane] });
	} else {
		const order = layout === 'sort' ? [...items].sort((a, b) => a.tokens - b.tokens) : items;
		for (let i = 0; i < order.length; i += PER_BATCH) {
			const group = order.slice(i, i + PER_BATCH);
			batches.push({ width: Math.max(...group.map((r) => r.tokens)), lanes: group.map((r) => [r]) });
		}
	}
	const real = rows.reduce((a, b) => a + b, 0);
	const space = batches.reduce((n, b) => n + b.width * b.lanes.length, 0);
	return { batches, real, space, wasted: 1 - real / space };
}

export const MACHINES = [
	{ id: 'm4', name: 'Apple M4', speed: 120 },
	{ id: 'm4pro', name: 'Apple M4 Pro', speed: 273 },
	{ id: 'm4max', name: 'Apple M4 Max, top version', speed: 546 },
	{ id: 'h100', name: 'NVIDIA H100', speed: 3350 },
];
/** Milliseconds for each token that we measured on an M4 Pro on one day with mlx_lm. */
export const MEASURED = [
	{ name: '2B, 4 bits', size: 1.06, ms: 5.9 },
	{ name: '4B, 4 bits', size: 2.37, ms: 12.3 },
	{ name: '4B, 6 bits', size: 3.42, ms: 16.8 },
];
/** Milliseconds to read `size` GB once at `speed` GB a second. */
export const floorMs = (size: number, speed: number) => (size / speed) * 1000;
