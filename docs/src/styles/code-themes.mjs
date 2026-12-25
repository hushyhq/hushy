// @ts-check
// Two code themes from the site's own colours: indigo for what a line does, olive for text, gold for numbers.
/** @param {'light' | 'dark'} type @param {{ bg: string, ink: string, soft: string, indigo: string, olive: string, gold: string }} c */
const theme = (type, c) => ({
  name: `hushy-${type}`,
  type,
  colors: { 'editor.background': c.bg, 'editor.foreground': c.ink },
  tokenColors: [
    { settings: { foreground: c.ink } },
    { scope: ['comment', 'punctuation.definition.comment'], settings: { foreground: c.soft } },
    { scope: ['string', 'string.unquoted', 'markup.inline.raw'], settings: { foreground: c.olive } },
    { scope: ['constant.numeric', 'constant.language', 'constant.other.option'], settings: { foreground: c.gold } },
    { scope: ['keyword', 'storage', 'entity.name.function', 'support.function', 'entity.name.tag', 'support.type.property-name'], settings: { foreground: c.indigo } },
    { scope: ['keyword.operator', 'punctuation'], settings: { foreground: c.ink } },
  ],
});

export const codeThemes = [
  theme('dark', { bg: '#111317', ink: '#eceef2', soft: '#9aa1ad', indigo: '#a9b2ff', olive: '#d3f071', gold: '#ffc24d' }),
  theme('light', { bg: '#eceee7', ink: '#1b1d17', soft: '#5a5f54', indigo: '#3646c8', olive: '#43600a', gold: '#8a5200' }),
];
