// The published run files, made small for the page, and the drawing that the server and the browser share.
export type Point = [step: number, value: number];
export type Measure = 'valid' | 'train' | 'rate';
export interface Run {
	id: string; name: string; group: string; rows: string;
	best: number; bestStep: number; steps: number; minutes: number;
	four: number | null; six: number | null; eight: number | null; full: number | null;
	valid: Point[]; train: Point[]; rate: Point[];
}
export const MEASURES: Record<Measure, string> = { valid: 'Validation loss', train: 'Training loss', rate: 'Learning rate' };
export const SLOTS = ['A', 'B', 'C', 'D'] as const;
const TRAIN_POINTS = 24, RATE_POINTS = 24, WARM_UP_POINTS = 12;

export function parseCsv(text: string): Record<string, string>[] {
	const cells = (line: string) => [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map((m) => m[1]?.replaceAll('""', '"') ?? m[2] ?? '');
	const [head, ...lines] = text.trim().split('\n');
	const columns = cells(head!);
	return lines.map((line) => Object.fromEntries(cells(line).map((value, i) => [columns[i], value])));
}

/** Average neighbours, so that a noisy line of 100 points becomes a readable one of about 24. */
function average(points: Point[], count: number): Point[] {
	const size = Math.max(1, Math.ceil(points.length / count));
	return Array.from({ length: Math.ceil(points.length / size) }, (_, i) => {
		const part = points.slice(i * size, (i + 1) * size);
		const mean = (n: 0 | 1) => part.reduce((sum, p) => sum + p[n], 0) / part.length;
		return [Math.round(mean(0)), Number(mean(1).toPrecision(4))];
	});
}

/** Keep the short climb at the start whole, then every nth point and the last. */
function thin(points: Point[]): Point[] {
	const every = Math.ceil(points.length / RATE_POINTS);
	return points.filter((_, i) => i < WARM_UP_POINTS || i % every === 0 || i === points.length - 1).map(([s, v]) => [s, Number(v.toPrecision(3))]);
}

export function toRuns(runsCsv: string, historyCsv: string): Run[] {
	const history = Map.groupBy(parseCsv(historyCsv), (h) => h.run!);
	const score = (text?: string) => (text ? Number(text) : null);
	return parseCsv(runsCsv).map((r) => {
		const curve = (column: string): Point[] => (history.get(r.run!) ?? []).filter((h) => h[column]).map((h) => [Number(h.step), Number(h[column])]);
		return {
			id: r.run!, name: r.name!, group: r.group!, rows: r.valid_set!, best: Number(r.best_valid_loss), bestStep: Number(r.best_step),
			steps: Number(r.steps_run), minutes: Number(r.minutes), four: score(r.public300_4bit), six: score(r.public300_6bit), eight: score(r.public300_8bit), full: score(r.public300_bf16),
			valid: curve('valid_loss').map(([s, v]) => [s, Number(v.toPrecision(4))]), train: average(curve('train_loss'), TRAIN_POINTS), rate: thin(curve('learning_rate')),
		};
	});
}

export const show = (value: number) => (value === 0 ? '0' : Math.abs(value) < 0.0005 ? value.toExponential(1).replace('.0e', 'e') : String(Number(value.toPrecision(3))));

/** Three digits, with the zeros kept, so that a column of numbers lines up. */
const digits = (value: number) => (Math.abs(value) < 0.0005 ? show(value) : value.toPrecision(3));

/** The last value logged at or before a step, in words when there is none. */
export function reading(run: Run, measure: Measure, step: number): string {
	if (step > run.steps) return 'ended';
	const value = run[measure].filter(([s]) => s <= step).at(-1)?.[1];
	return value === undefined ? 'none yet' : digits(value);
}

/** The numbers of one table row: the curve at a step, the lowest loss, and the scores. */
export function numbers(run: Run, measure: Measure, step: number): string[] {
	const other = run.six !== null ? `${run.six} at 6 bits` : run.eight !== null ? `${run.eight} at 8 bits` : 'none';
	return [reading(run, measure, step), `${digits(run.best)} at step ${run.bestStep}`, String(run.four ?? other), String(run.full ?? 'none')];
}

const nice = (span: number) => {
	const size = 10 ** Math.floor(Math.log10(span / 4));
	return ([1, 2, 2.5, 5, 10].find((m) => m * size >= span / 4) ?? 10) * size;
};
const escape = (text: string) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
const mark = (slot: number, x: number, y: number, r: number) =>
	[`<circle cx="${x}" cy="${y}" r="${r}"/>`, `<rect x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}"/>`,
		`<path d="M${x} ${y - r * 1.3}L${x + r * 1.3} ${y + r}H${x - r * 1.3}Z"/>`, `<path d="M${x} ${y - r * 1.4}L${x + r * 1.4} ${y}L${x} ${y + r * 1.4}L${x - r * 1.4} ${y}Z"/>`][slot]!;

/** Draw up to four runs. A slot keeps its colour, dash and mark when other slots change. */
export function draw(slots: (Run | null)[], measure: Measure, step: number, W = 720): string {
	const chosen = slots.flatMap((run, slot) => (run && run[measure].length ? [{ run, slot }] : []));
	if (!chosen.length) return `<svg viewBox="0 0 ${W} 80" role="img" aria-label="No run chosen"><text x="${W / 2}" y="44" text-anchor="middle">${slots.some(Boolean) ? 'This run logged no value of this kind.' : 'Choose a run to draw it.'}</text></svg>`;
	const H = Math.round(Math.min(340, W * 0.62)), L = 50, R = 30, T = 14, B = 42;
	const values = chosen.flatMap(({ run }) => run[measure].map((p) => p[1])), top = Math.max(...values), low = Math.min(...values);
	const base = measure === 'rate' || low < top / 3 ? 0 : low - (top - low) * 0.08;
	const gap = nice(top - base), first = Math.ceil(base / gap) * gap, last = Math.max(...chosen.map(({ run }) => run.steps));
	const x = (s: number) => Number((L + (s / last) * (W - L - R)).toFixed(1)), y = (v: number) => Number((T + (1 - (v - base) / ((top - base) * 1.04)) * (H - T - B)).toFixed(1));
	const xGap = nice(last * (W < 480 ? 1.4 : 1));
	const grid = Array.from({ length: Math.floor((top * 1.04 - first) / gap + 1e-9) + 1 }, (_, i) => first + i * gap)
		.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 7}" y="${y(v) + 4}" text-anchor="end">${show(Number(v.toPrecision(3)))}</text>`);
	const ticks = Array.from({ length: Math.floor(last / xGap) + 1 }, (_, i) => i * xGap).map((s) => `<text x="${x(s)}" y="${H - B + 18}" text-anchor="middle">${s.toLocaleString('en-US')}</text>`);
	const ends = chosen.map(({ run, slot }) => ({ slot, y: y(run[measure].at(-1)![1]), x: x(run[measure].at(-1)![0]) })).sort((a, b) => a.y - b.y);
	const near = (a: { x: number }, b: { x: number }) => Math.abs(a.x - b.x) < 24;
	ends.forEach((e, i) => { const above = ends[i - 1]; if (above && near(e, above)) e.y = Math.max(e.y, above.y + 15); });
	ends.reduceRight<(typeof ends)[number] | undefined>((below, e) => { e.y = Math.min(e.y, below && near(e, below) ? below.y - 15 : H - B - 4); return e; }, undefined);
	const lines = chosen.map(({ run, slot }) => {
		const kept = measure === 'valid' ? run.valid.find(([s]) => s === run.bestStep) : undefined;
		const dots = measure === 'valid' ? run.valid.map(([s, v]) => mark(slot, x(s), y(v), 2.6)).join('') : '';
		return `<g class="run s${slot}"><polyline points="${run[measure].map(([s, v]) => `${x(s)},${y(v)}`).join(' ')}"/>${dots}${kept ? `<circle class="kept" cx="${x(kept[0])}" cy="${y(kept[1])}" r="8"/>` : ''}</g>`;
	});
	const tags = ends.map((e) => `<text class="tag-end" x="${e.x + 11}" y="${e.y + 4}">${SLOTS[e.slot]}</text>`);
	const said = chosen.map(({ run, slot }) => `${SLOTS[slot]}, ${run.name}: starts at ${show(run[measure][0]![1])} and ends at ${show(run[measure].at(-1)![1])}`).join('. ');
	return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escape(`${MEASURES[measure]} by training step. ${said}`)}">${grid.join('')}${ticks.join('')}`
		+ `<text x="${(L + W - R) / 2}" y="${H - 5}" text-anchor="middle">Training step</text><line class="ruler" x1="${x(Math.min(step, last))}" x2="${x(Math.min(step, last))}" y1="${T}" y2="${H - B}"/>${lines.join('')}${tags.join('')}</svg>`;
}
