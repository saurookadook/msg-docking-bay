import { fileURLToPath, URL } from 'node:url';

import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const safeSetInt = (val: unknown, fallback: number): number =>
  typeof val === 'string' ? parseInt(val, 10) : fallback;

/**
 * @description Read a variable the dev server cannot run without (NODE-10).
 * @throws {Error} When the variable is unset or empty.
 */
function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) {
    throw new Error(
      `[requireEnv] : '${name}' must be set to serve the app (.env.example)`,
    );
  }
  return value;
}

/**
 * @description The 3D libraries only the lazy hangar kit (`src/hangar/`) loads: three.js,
 * React Three Fiber and drei, and the helpers only they use. The build puts them in their
 * own vendor chunk, apart from the kit's own code.
 * @note The group does not pull in their dependencies (React stays in the main chunk), so
 * every package here must be one the rest of the app never imports: if `src/` outside
 * the kit imports one, the main chunk would load this whole chunk up front. Each helper
 * is listed so the vendor chunk never imports from the kit's chunk and back.
 */
const THREE_MODULES = /[\\/]node_modules[\\/]three[\\/]/;
const REACT_THREE_MODULES = new RegExp(
  String.raw`[\\/]node_modules[\\/]` +
    String.raw`(?:three-stdlib|@react-three[\\/][^\\/]+|its-fine|react-use-measure|suspend-react|zustand|@babel[\\/]runtime)` +
    String.raw`[\\/]`,
);

export default defineConfig(({ command, mode }) => {
  const { FRONTEND_PORT, LOG_LEVEL, MOCK_API } = process.env;
  // Only the dev server sits behind the proxy; Vitest (mode `test`) and Storybook also
  // load this file without it.
  const isProxiedDevServer =
    command === 'serve' && mode !== 'test' && process.env.STORYBOOK !== 'true';

  return {
    plugins: [react()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    build: {
      // NOTE: only the lazy three.js chunk (~750 kB minified) passes the default 500 kB,
      // and three.js has no smaller entry to import. It loads only in hangar mode.
      chunkSizeWarningLimit: 800,
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              {
                includeDependenciesRecursively: false,
                name: 'three',
                test: THREE_MODULES,
              },
              {
                includeDependenciesRecursively: false,
                name: 'react-three',
                test: REACT_THREE_MODULES,
              },
            ],
          },
        },
      },
    },
    server: {
      host: true,
      port: safeSetInt(FRONTEND_PORT, 5173),
      strictPort: true,
      ...(isProxiedDevServer && {
        // The browser reaches Vite only through the proxy at https://APP_DOMAIN, so the
        // HMR socket connects to the proxy's port, not Vite's (ENV-37, ENV-40).
        allowedHosts: [requireEnv('APP_DOMAIN')],
        hmr: { clientPort: Number(requireEnv('PROXY_HTTPS_PORT')) },
      }),
    },
    define: {
      'import.meta.env.LOG_LEVEL': JSON.stringify(LOG_LEVEL || 'INFO'),
      // Always false for `vite build`, so a production bundle never contains Mirage.
      'import.meta.env.MOCK_API': JSON.stringify(
        command !== 'build' && MOCK_API === 'true',
      ),
    },
  };
});
