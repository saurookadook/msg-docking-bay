/**
 * @description Reloads the page. An object, so tests can spy on `pageReload.reload`
 * (jsdom cannot navigate).
 */
export const pageReload = {
  /** @param location the location to reload; the page's own by default */
  reload(location: Pick<Location, 'reload'> = window.location): void {
    location.reload();
  },
};
