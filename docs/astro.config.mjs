// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { sections } from './src/nav.mjs';
import { codeThemes } from './src/styles/code-themes.mjs';

const repo = 'https://github.com/hushyhq/hushy';

export default defineConfig({
  site: 'https://docs.tryhushy.com',
  telemetry: false,
  integrations: [
    starlight({
      title: 'Hushy',
      description: 'On-device dictation and meeting notes for the Mac: how to use it, how it works, and how to train a model like the ones it runs.',
      social: [{ icon: 'github', label: 'GitHub', href: repo }],
      editLink: { baseUrl: `${repo}/edit/main/docs/` },
      lastUpdated: false,
      customCss: ['./src/styles/tokens.css', './src/styles/chrome.css', './src/styles/prose.css'],
      routeMiddleware: './src/sectionSidebar.ts',
      components: {
        Head: './src/components/layout/Head.astro',
        Header: './src/components/layout/Header.astro',
        Hero: './src/components/layout/Hero.astro',
        PageTitle: './src/components/layout/PageTitle.astro',
        Sidebar: './src/components/layout/Sidebar.astro',
      },
      expressiveCode: {
        themes: /** @type {any} */ (codeThemes),
        styleOverrides: {
          borderRadius: '0.625rem',
          borderWidth: '0px',
          codeFontFamily: 'var(--sl-font-mono)',
          codeFontSize: '0.875rem',
          codeLineHeight: '1.7',
          codePaddingBlock: '1rem',
          codePaddingInline: '1.25rem',
          frames: { shadowColor: 'transparent' },
        },
      },
      sidebar: sections.flatMap((section) => section.groups ?? []),
    }),
  ],
});
