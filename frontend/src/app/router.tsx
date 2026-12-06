import type { RouteObject } from 'react-router';

import { ROOT_ROUTE_ID } from '@/constants';
import { Root, RootPending } from '@/layouts';
import {
  CharacterDetails,
  CharacterList,
  DesignerDetails,
  DesignerList,
  HealthCheck,
  Home,
  MobileSuitDetails,
  MobileSuitList,
  NotFound,
  OrganizationDetails,
  OrganizationList,
  WorkDetails,
  WorkList,
} from '@/pages';

import { resolveLanding, shouldRevalidateLanding } from './landing';

/** @description Every route in the app. Tests build a memory router from it (REACT-24). */
export const routerConfig: RouteObject[] = [
  {
    id: ROOT_ROUTE_ID,
    path: '/',
    element: <Root />,
    HydrateFallback: RootPending,
    loader: resolveLanding,
    shouldRevalidate: shouldRevalidateLanding,
    children: [
      { index: true, element: <Home /> },
      { path: 'health-check', element: <HealthCheck /> },
      { path: 'characters', element: <CharacterList /> },
      { path: 'characters/:characterSlug', element: <CharacterDetails /> },
      { path: 'mechanical-designers', element: <DesignerList /> },
      {
        path: 'mechanical-designers/:mechanicalDesignerSlug',
        element: <DesignerDetails />,
      },
      { path: 'mobile-suits', element: <MobileSuitList /> },
      { path: 'mobile-suits/:mobileSuitSlug', element: <MobileSuitDetails /> },
      { path: 'organizations', element: <OrganizationList /> },
      {
        path: 'organizations/:organizationSlug',
        element: <OrganizationDetails />,
      },
      { path: 'works', element: <WorkList /> },
      { path: 'works/:workSlug', element: <WorkDetails /> },
      { path: '*', element: <NotFound /> },
    ],
  },
];
