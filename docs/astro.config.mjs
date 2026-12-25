// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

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
      sidebar: [
        { label: 'Start here', items: [{ slug: 'index', label: 'Home' }, 'build/from-source'] },
        { label: 'Using Hushy', items: [{ slug: 'using', label: 'Keys, tones and notes' }, 'using/privacy'] },
        {
          label: 'How it works',
          items: ['how-it-works/pipeline', 'how-it-works/cleanup-and-guards'],
        },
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
            { label: '5. Put it together', items: ['learn/the-whole-machine', 'learn/by-hand', 'learn/run-logs', 'learn/test-yourself'] },
            'learn/glossary',
          ],
        },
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
        { label: 'Contributing', items: ['contributing'] },
      ],
    }),
  ],
});
