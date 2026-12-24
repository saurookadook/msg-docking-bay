import { defineConfig, mergeConfig } from 'vitest/config';

import viteConfig from './vite.config.ts';

export default defineConfig((configEnv) =>
  mergeConfig(
    viteConfig(configEnv),
    defineConfig({
      resolve: {
        // NOTE: these packages have no `exports`, so tests would load their CJS `main` builds,
        // which `require('three')`, and three.js deprecates that (THREE_CJS_DEPRECATED). Point
        // each at its ESM `module` build. Changing `mainFields` for every package instead
        // breaks the router tests.
        alias: [
          { find: /^@react-three\/drei$/, replacement: '@react-three/drei/index.js' },
          {
            find: /^@react-three\/fiber$/,
            replacement: '@react-three/fiber/dist/react-three-fiber.esm.js',
          },
          {
            find: /^@react-three\/test-renderer$/,
            replacement:
              '@react-three/test-renderer/dist/react-three-test-renderer.esm.js',
          },
          { find: /^maath$/, replacement: 'maath/dist/maath.esm.js' },
          { find: /^meshline$/, replacement: 'meshline/dist/index.js' },
          { find: /^three-mesh-bvh$/, replacement: 'three-mesh-bvh/src/index.js' },
          {
            find: /^(troika-three-(?:text|utils))$/,
            replacement: '$1/dist/$1.esm.js',
          },
        ],
      },
      test: {
        environment: 'jsdom',
        globals: false,
        setupFiles: ['./src/utils/testing/setupTests.ts'],
        include: ['src/**/*.test.{ts,tsx}'],
        // NOTE: inlined so that Vite, not Node, resolves their imports and the aliases apply.
        server: { deps: { inline: [/@react-three\//] } },
        coverage: {
          provider: 'v8',
          include: ['src/**/*.{ts,tsx}'],
          exclude: [
            'src/**/*.stories.tsx',
            'src/**/*.test.{ts,tsx}',
            'src/__mocks__/**',
            'src/utils/testing/**',
            'src/main.tsx',
          ],
        },
      },
    }),
  ),
);
