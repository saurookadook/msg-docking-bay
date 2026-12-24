import type { Decorator, Preview } from '@storybook/react-vite';
import { useState } from 'react';
import { createMemoryRouter, RouterProvider, type LoaderFunction } from 'react-router';

import { makeMirageServer, type MirageRouteOverrides } from '@/__mocks__/mirageServer';
import { AppStoreProvider } from '@/store';

import '@/index.css';
import '@/app/App.css';

export type MirageParameters = {
  /**
   * @description The story route's loader, for a component that reads loader data
   * (`Root` reads `resolveLanding`'s).
   */
  loader?: LoaderFunction;
  /** @description Route overrides for this story's Mirage server. */
  mirage?: MirageRouteOverrides;
  /**
   * @description The route pattern the story is mounted at, so a page reads its params
   * (`/mobile-suits/:mobileSuitSlug`). Defaults to `*`.
   */
  path?: string;
  /** @description The path the story's memory router starts at. */
  route?: string;
};

/** @description What a story with a `loader` shows while it runs: nothing. */
function StoryPending() {
  return null;
}

function StoryRouter({
  initialEntry,
  loader,
  path,
  Story,
}: {
  initialEntry: string;
  loader?: LoaderFunction;
  path: string;
  Story: React.ComponentType;
}) {
  const [router] = useState(() =>
    createMemoryRouter(
      [
        loader === undefined
          ? { path, element: <Story /> }
          : { path, element: <Story />, HydrateFallback: StoryPending, loader },
      ],
      { initialEntries: [initialEntry] },
    ),
  );
  return <RouterProvider router={router} />;
}

const withAppProviders: Decorator = (Story, { parameters }) => (
  <AppStoreProvider>
    <StoryRouter
      initialEntry={(parameters as MirageParameters).route ?? '/'}
      loader={(parameters as MirageParameters).loader}
      path={(parameters as MirageParameters).path ?? '*'}
      Story={Story}
    />
  </AppStoreProvider>
);

const preview: Preview = {
  decorators: [withAppProviders],
  beforeEach({ parameters }) {
    const server = makeMirageServer({
      overrides: (parameters as MirageParameters).mirage,
    });
    return () => server.shutdown();
  },
};

export default preview;
