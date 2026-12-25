// @ts-check
// The site's sections, in one place. astro.config.mjs builds the sidebar from `groups`. The header shows one link for each
// section, and src/sectionSidebar.ts shows only the groups of the section that you are in.

/** @typedef {{ name: string, href: string, groups: import('@astrojs/starlight/types').StarlightUserConfig['sidebar'] }} Section */

/** @type {Section[]} */
export const sections = [
  {
    name: 'Learn',
    href: '/learn/',
    groups: [
      {
        label: 'Learn to train a model',
        items: [
          { slug: 'learn', label: 'Course overview' },
          {
            label: '1. What training is',
            items: ['learn/what-is-a-model', 'learn/how-a-model-learns', 'learn/inside-a-language-model', 'learn/where-models-come-from'],
          },
          {
            label: '2. Fine-tune a model',
            items: ['learn/first-model', 'learn/how-it-works', 'learn/lora', 'learn/optimisers', 'learn/read-results', 'learn/evaluate', 'learn/data', 'learn/settings'],
          },
          {
            label: '3. Make it fit, make it fast',
            items: ['learn/memory', 'learn/faster-training', 'learn/teraflops', 'learn/faster-answers'],
          },
          { label: '4. Go further', items: ['learn/beyond-examples'] },
          {
            label: '5. Put it together',
            items: ['learn/the-whole-machine', 'learn/by-hand', 'learn/run-logs', 'learn/test-yourself'],
          },
          'learn/glossary',
        ],
      },
    ],
  },
  {
    name: 'Train',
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
    name: 'Our models',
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
    name: 'The app',
    href: '/using/',
    groups: [
      { label: 'Using Hushy', items: [{ slug: 'using', label: 'Keys, tones and notes' }, 'using/privacy'] },
      { label: 'How it works', items: ['how-it-works/pipeline', 'how-it-works/cleanup-and-guards'] },
      { label: 'Build and contribute', items: ['build/from-source', 'contributing'] },
    ],
  },
];
