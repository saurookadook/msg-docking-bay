import { describe, expect, it, vi } from 'vitest';

import { pageReload } from './pageReload';

describe('pageReload', () => {
  describe("'reload' method", () => {
    it('reloads the location it is given', () => {
      const location = { reload: vi.fn() };

      pageReload.reload(location);

      expect(location.reload).toHaveBeenCalledOnce();
    });
  });
});
