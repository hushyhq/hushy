// What happened to us, and what you can take from it. One entry for each page under /learn/. The home page, the overview and
// the top of each page all read it from here. Every number is on the page itself, or in training/runs/.
export interface Learnt { moment: string; detail: string; take: string }

export const learnt: Record<string, Learnt> = {
	'what-is-a-model': {
		moment: 'Our model is a 3.42 GB file of numbers.',
		detail: 'There are 4.21 billion of them. To teach it our job, we trained 61 million.',
		take: 'What a model is, what its numbers do, and what training changes.',
	},
	'how-a-model-learns': {
		moment: 'Our 2B learned its job in 876 small steps.',
		detail: 'Its loss, which says how wrong it is, fell from 0.26 to 0.06 on the way.',
		take: 'What loss, slope and learning rate are, from one example you can work out by hand.',
	},
	'inside-a-language-model': {
		moment: 'One small model ran out of memory. Another trained in 2.4 GB.',
		detail: 'Qwen3.5-0.8B reached 20 GB on our Mac and stopped at the first step. Qwen3-0.6B did the job. The difference was in the design.',
		take: 'How a sentence travels through a model, what attention does, and which parts training touches.',
	},
	'where-models-come-from': {
		moment: 'An open model passed 60 of our 68 tests before we trained anything.',
		detail: 'Apple’s built-in model passed 64. The gap was small enough to train away, so we didn’t build a model from nothing.',
		take: 'The stages a model goes through, and how to decide if your problem needs training at all.',
	},
	'first-model': {
		moment: 'We went from 40 right answers to 318 in three minutes.',
		detail: 'That is out of 500, on an M4 Pro. The model is small and the data is public, so you can repeat all of it.',
		take: 'How to train a language model on your own Mac, measure it before and after, and talk to it.',
	},
	'how-it-works': {
		moment: 'Nearly everything one row taught sat in a single word.',
		detail: 'We followed a training row through the model. It could already guess the rest of the answer.',
		take: 'What a training row looks like to the model, which part it learns from, and what can go wrong with the rest.',
	},
	lora: {
		moment: 'We trained a 4B model on a graphics card with 12 GB.',
		detail: 'Training every weight would need about 67 GB. With LoRA on a rounded model, ours peaked at 9.5.',
		take: 'How LoRA works on a table small enough to check, how to choose a rank, and what alpha, merging and QLoRA are.',
	},
	optimisers: {
		moment: 'Doubling one number was worth about 9 points.',
		detail: 'It was the learning rate. The average score of our 2B went from 218.5 to 227.7 of 300.',
		take: 'How to read the training half of a config file, and what each line does to the steps.',
	},
	'read-results': {
		moment: 'Our lowest loss came from a model that got 137 of 300 right.',
		detail: 'Its rows were easy, because 40% of the answers were copies. Later models had a higher loss and scored over 200.',
		take: 'How to see if a model is learning or memorising, and how to tell a real gain from a lucky one.',
	},
	evaluate: {
		moment: 'A broken check cost us 23 points in one day.',
		detail: 'The model was fine. Our app was refusing correct answers, and only a test of the whole app could show it.',
		take: 'How to build a small test for your own job, choose a score, and know how large a gain has to be.',
	},
	data: {
		moment: 'Our first model learned to copy.',
		detail: '40% of its training answers were the same as the input. We had wanted to teach restraint.',
		take: 'Where good rows come from, how to check them, and how to keep your test out of them.',
	},
	settings: {
		moment: 'We doubled LoRA’s rank and gained nothing we could trust.',
		detail: 'It was 5 points in one pair of runs and 2 in another. Luck alone has moved our score by 18.',
		take: 'How to write a first config for your own job, and which line to change when it goes wrong.',
	},
	memory: {
		moment: 'At 4 bits, our larger model got worse at corrections.',
		detail: 'It lost 29 answers of 500. At 6 bits it lost none, so it ships at 6. The smaller model was fine at 4.',
		take: 'How to estimate if a model fits on your machine, and how many bits to store it in.',
	},
	'faster-training': {
		moment: 'Our first rented H100 was ten times slower than our own PC.',
		detail: 'Too few CPU cores were feeding it, and it compiled its code again for each new row length.',
		take: 'How to find out why a training run is slow, and which setting to try first.',
	},
	teraflops: {
		moment: 'We were using 8.8% of the GPU we paid for.',
		detail: 'We kept the GPU, changed the software around it, and went from 87 to 225 teraflops.',
		take: 'How to work out how fast a job runs, how fast it could run, and what stops it.',
	},
	'faster-answers': {
		moment: 'One change took an answer from 1,848 ms to 214.',
		detail: 'It was the same model on the same Mac. We stopped it from reading the same instructions again.',
		take: 'How to work out the speed limit of your machine, and which half of the wait to fix.',
	},
	'beyond-examples': {
		moment: 'The version that judges preferred did not ship.',
		detail: 'Reinforcement learning won our blind comparison 72 to 31. Then it lost small amounts on public tests.',
		take: 'What distillation, preference tuning and reinforcement learning are, and which problem each one fits.',
	},
	'the-whole-machine': {
		moment: 'We trained more than 60 models, with one loop behind them all.',
		detail: 'Three of them ship. Every mistake on these pages happened somewhere in that loop.',
		take: 'How to draw the whole of training from memory, and explain any part of it.',
	},
	'by-hand': {
		moment: 'Our tool said 2.35. The real number was 0.53.',
		detail: 'It was counting a padding token after each answer. Working out the loss ourselves is what showed it.',
		take: 'Every important sum in training, done once on paper, so that no formula can hide what it means.',
	},
	'run-logs': {
		moment: 'We had left a weak run out of our story.',
		detail: 'We told people that our best recipe scored 234 and 229. The log had a third run of it, at 220.',
		take: 'How to open a folder of training logs, find out what happened, and spot the numbers you shouldn’t trust.',
	},
	'test-yourself': {
		moment: 'We explained a speed-up, and we were wrong.',
		detail: 'We said 57%. The log showed that a profiler had slowed the run we compared with, and the real gain was 11%.',
		take: 'What you really understand, and which page to read again.',
	},
};
