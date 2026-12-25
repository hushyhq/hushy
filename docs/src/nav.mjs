// @ts-check
// The site's sections, in one place. astro.config.mjs builds the sidebar from `groups`. The header shows one link for each
// section, and src/sectionSidebar.ts shows only the groups of the section that you are in.

/** @typedef {{ name: string, href: string, groups: import('@astrojs/starlight/types').StarlightUserConfig['sidebar'] }} Section */

/** @type {Section[]} */
export const sections = [
  {
    name: 'Our story',
    href: '/models/',
    groups: [
      {
        label: 'How we trained our models',
        items: [
          { slug: 'models', label: 'The story' },
          'models/data',
          'models/recipe',
          'models/measurement',
          'models/history',
          'models/lessons',
        ],
      },
    ],
  },
  {
    name: 'Learn',
    href: '/learn/',
    groups: [
      {
        label: 'What you can learn',
        items: [
          { slug: 'learn', label: 'What our runs can teach you' },
          {
            label: 'What training is',
            items: ['learn/what-is-a-model', 'learn/how-a-model-learns', 'learn/inside-a-language-model', 'learn/where-models-come-from'],
          },
          {
            label: 'Fine-tune a model',
            items: ['learn/first-model', 'learn/how-it-works', 'learn/lora', 'learn/optimisers', 'learn/read-results', 'learn/evaluate', 'learn/data', 'learn/settings'],
          },
          {
            label: 'Make it fit, make it fast',
            items: ['learn/memory', 'learn/faster-training', 'learn/teraflops', 'learn/faster-answers'],
          },
          { label: 'Go further', items: ['learn/beyond-examples'] },
          {
            label: 'Put it together',
            items: ['learn/the-whole-machine', 'learn/by-hand', 'learn/run-logs', 'learn/test-yourself'],
          },
          'learn/glossary',
        ],
      },
    ],
  },
  {
    name: 'Train yours',
    href: '/train/overview/',
    groups: [
      {
        label: 'Train a larger model',
        items: [
          'train/overview',
          'train/setup',
          'train/modal',
          'train/meeting-extract',
          'train/cleanup',
          'train/convert-and-run',
          'measure/accuracy',
          'train/speed',
          'train/reinforcement',
        ],
      },
    ],
  },
  {
    name: 'The app',
    href: '/using/',
    groups: [
      { label: 'Using Hushy', items: [{ slug: 'using', label: 'Keys, tones and notes' }, 'using/privacy'] },
      { label: 'How it works', items: ['how-it-works/pipeline', 'how-it-works/cleanup-and-guards'] },
      { label: 'Build and contribute', items: ['build/from-source', 'contributing'] },
    ],
  },
];
