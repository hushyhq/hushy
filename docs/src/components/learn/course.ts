// The course, read from the sidebar (order and parts) and from the lesson files (title, time and stations), so that a
// lesson says each of these once.
import { sections } from '../../nav.mjs';
import type { StationId } from './stations';

export interface Lesson { slug: string; title: string; description: string; time?: string; here: StationId[] }

const files = import.meta.glob<string>('../../content/docs/learn/*.mdx', { query: '?raw', import: 'default', eager: true });

const read = (id: string): Lesson => {
	const slug = id.replace('learn/', '');
	const text = files[`../../content/docs/learn/${slug}.mdx`];
	if (!text) throw new Error(`The course lists ${id}, and there is no file for it.`);
	const find = (pattern: RegExp) => text.match(pattern)?.[1]?.trim();
	const here = find(/<Lesson[^>]*\shere=\{\[([^\]]*)\]\}/);
	return {
		slug,
		title: find(/^title:\s*["']?(.+?)["']?\s*$/m) ?? slug,
		description: find(/^description:\s*["']?(.+?)["']?\s*$/m) ?? '',
		time: find(/<Lesson[^>]*\stime="([^"]+)"/),
		here: (here?.match(/[a-z]+/g) ?? []) as StationId[],
	};
};

type Group = { label: string; items: string[] };
const course = sections.find((section) => section.name === 'Learn')!.groups![0] as unknown as { items: (Group | string | { slug: string })[] };

export const parts = course.items
	.filter((item): item is Group => typeof item === 'object' && 'items' in item)
	.map((group, i) => ({ n: i + 1, name: group.label, lessons: group.items.map(read) }));

export const lessons = parts.flatMap((part) => part.lessons);

/** Lessons about one station. A lesson that covers nearly all of them is not about any one. */
export const lessonsAt = (id: StationId) => lessons.filter((l) => l.here.includes(id) && l.here.length < 7);

/** The whole course in hours, to the nearest half, from the minutes that the lessons give. */
export const hours = Math.round(lessons.reduce((sum, l) => sum + Number(l.time?.match(/\d+/)?.[0] ?? 0), 0) / 30) / 2;
