import { defineVitestProject } from '@nuxt/test-utils/config'
import { defineConfig } from 'vitest/config'

// Two projects, one config. `unit`: plain Node, fast; a spec that needs a DOM starts with
// `// @vitest-environment jsdom`. `nuxt`: the specs named `*.nuxt.spec.ts`, which run inside a
// Nuxt app (auto-imports, composables, components) on jsdom. Both shuffle their tests: a spec
// that depends on the one before it fails here, not in a colleague's branch (`--sequence.seed=N`
// replays an order).
const EXCLUDED = ['**/node_modules/**', '**/.nuxt/**', '**/.output/**']

export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: 'unit',
          environment: 'node',
          include: ['test/unit/**/*.spec.ts'],
          exclude: [...EXCLUDED, '**/*.nuxt.spec.ts'],
          sequence: { shuffle: true },
        },
      },
      await defineVitestProject({
        test: {
          name: 'nuxt',
          environment: 'nuxt',
          environmentOptions: { nuxt: { domEnvironment: 'jsdom' } },
          include: ['test/nuxt/**/*.nuxt.spec.ts'],
          exclude: EXCLUDED,
          sequence: { shuffle: true },
        },
      }),
    ],
  },
})
