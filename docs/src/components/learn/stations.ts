/** The nine stations of the machine, in order. Every lesson sits at one or more of them. */
export const stations = [
	{ id: 'example', name: 'Example', say: 'One row to learn from. It holds what a person said and what the model should write.' },
	{ id: 'tokens', name: 'Tokens', say: 'The text, cut into pieces. Each piece is swapped for its number in a fixed list, because the model can only do arithmetic.' },
	{ id: 'model', name: 'Model', say: 'Layers of weights. The numbers go in at one end, and every layer changes them on the way through.' },
	{ id: 'guess', name: 'Guess', say: 'Odds for every word that could come next. They add up to 100%.' },
	{ id: 'loss', name: 'Loss', say: 'How wrong the guess was, as one number. Zero is perfect.' },
	{ id: 'slopes', name: 'Slopes', say: 'For each weight, which way to move it so that the loss gets smaller. Most people call them gradients.' },
	{ id: 'update', name: 'Update', say: 'The optimiser moves every weight a little, the way its slope says. Then the next rows go in, thousands of times.' },
	{ id: 'file', name: 'File', say: 'The trained weights, rounded to fewer digits and saved.' },
	{ id: 'answer', name: 'Answer', say: 'The finished model at work, on a sentence that it has never seen.' },
] as const;

export type StationId = (typeof stations)[number]['id'];

/** The stations that repeat. After the last one, the next rows go in at the first. */
export const loop: readonly StationId[] = ['model', 'guess', 'loss', 'slopes', 'update'];

/** Heights for a nine-bar waveform, 0 to 1. The stations you are at are loud, and their neighbours a little less so. */
export const loudness = (here: readonly StationId[]) =>
	stations.map((_, i) => {
		const distance = Math.min(...here.map((id) => Math.abs(i - stations.findIndex((s) => s.id === id))));
		return distance === 0 ? 1 : distance === 1 ? 0.45 : 0.2;
	});

/** "Slopes and Update", or "the whole machine" when a page is about all of it. */
export const nameThe = (here: readonly StationId[]) => {
	if (here.length === stations.length) return 'the whole machine';
	const names = stations.filter((s) => here.includes(s.id)).map((s) => s.name);
	return names.length < 2 ? (names[0] ?? '') : `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`;
};
