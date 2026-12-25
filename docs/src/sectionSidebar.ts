import { defineRouteMiddleware, type StarlightRouteData } from '@astrojs/starlight/route-data';
import { sections } from './nav.mjs';

type Entry = StarlightRouteData['sidebar'][number];

const holdsCurrent = (entry: Entry): boolean => (entry.type === 'link' ? entry.isCurrent : entry.entries.some(holdsCurrent));

/** Show the sidebar of the section that you are in. The header links to the others. */
export const onRequest = defineRouteMiddleware((context) => {
	const route = context.locals.starlightRoute;
	const label = route.sidebar.find(holdsCurrent)?.label;
	const section = sections.find((s) => s.groups!.some((g) => typeof g === 'object' && 'label' in g && g.label === label));
	if (!section) return;
	const labels = section.groups!.map((g) => (g as { label: string }).label);
	const groups = route.sidebar.filter((entry) => labels.includes(entry.label));
	context.locals.section = section.name;
	route.sidebar = groups.length === 1 && groups[0].type === 'group' ? groups[0].entries : groups;
});
