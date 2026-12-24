import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { TOAST_AUTO_DISMISS_MS } from '@/constants';

import { Toast, type ToastProps } from '.';

function renderToast(props: Partial<ToastProps> = {}) {
  const onDismiss = vi.fn();
  const { rerender, unmount } = render(
    <Toast isOpen onDismiss={onDismiss} {...props}>
      Hangar lights offline
    </Toast>,
  );
  function rerenderToast(nextProps: Partial<ToastProps>) {
    rerender(
      <Toast isOpen onDismiss={onDismiss} {...props} {...nextProps}>
        Hangar lights offline
      </Toast>,
    );
  }
  return { onDismiss, rerenderToast, unmount };
}

describe('Toast', () => {
  it('renders an empty status region when closed', () => {
    renderToast({ isOpen: false });

    expect(screen.getByRole('status')).toBeEmptyDOMElement();
    expect(screen.queryByText('Hangar lights offline')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Dismiss' })).not.toBeInTheDocument();
  });

  it('shows its message in a status region', () => {
    renderToast();

    expect(screen.getByRole('status')).toHaveTextContent('Hangar lights offline');
    expect(screen.getByText('Notice')).toBeVisible();
  });

  it('fills the same status region when opened', () => {
    const { rerenderToast } = renderToast({ isOpen: false });
    const statusRegion = screen.getByRole('status');

    rerenderToast({ isOpen: true });

    expect(screen.getByRole('status')).toBe(statusRegion);
    expect(statusRegion).toHaveTextContent('Hangar lights offline');
    expect(within(statusRegion).getByRole('button', { name: 'Dismiss' })).toBeVisible();
  });

  it('puts its class and HTML attributes on the toast box', () => {
    renderToast({ className: 'custom-toast', id: 'hangar-toast' });

    const toastBox = screen.getByText('Hangar lights offline').closest('.toast');
    expect(toastBox).toHaveClass('custom-toast');
    expect(toastBox).toHaveAttribute('id', 'hangar-toast');
    expect(screen.getByRole('status')).not.toHaveClass('custom-toast');
  });

  it('labels the warning tone in words', () => {
    renderToast({ tone: 'warning' });

    expect(screen.getByText('Warning')).toBeVisible();
  });

  it('dismisses from its button', async () => {
    const user = userEvent.setup();
    const { onDismiss } = renderToast();

    await user.click(screen.getByRole('button', { name: 'Dismiss' }));

    expect(onDismiss).toHaveBeenCalledOnce();
  });

  describe('when left open', () => {
    beforeEach(() => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    });

    afterEach(() => {
      vi.useRealTimers();
    });

    it('dismisses itself after the default delay', () => {
      const { onDismiss } = renderToast();

      act(() => {
        vi.advanceTimersByTime(TOAST_AUTO_DISMISS_MS - 1);
      });
      expect(onDismiss).not.toHaveBeenCalled();

      act(() => {
        vi.advanceTimersByTime(1);
      });
      expect(onDismiss).toHaveBeenCalledOnce();
    });

    it('dismisses itself after a custom delay', () => {
      const { onDismiss } = renderToast({ autoDismissMs: 1000 });

      act(() => {
        vi.advanceTimersByTime(1000);
      });

      expect(onDismiss).toHaveBeenCalledOnce();
    });

    it('restarts the timer when reopened', () => {
      const { onDismiss, rerenderToast } = renderToast();
      act(() => {
        vi.advanceTimersByTime(TOAST_AUTO_DISMISS_MS - 1000);
      });

      rerenderToast({ isOpen: false });
      rerenderToast({ isOpen: true });
      act(() => {
        vi.advanceTimersByTime(TOAST_AUTO_DISMISS_MS - 1);
      });
      expect(onDismiss).not.toHaveBeenCalled();

      act(() => {
        vi.advanceTimersByTime(1);
      });
      expect(onDismiss).toHaveBeenCalledOnce();
    });

    it('clears the timer when closed', () => {
      const { onDismiss, rerenderToast } = renderToast();

      rerenderToast({ isOpen: false });
      act(() => {
        vi.advanceTimersByTime(TOAST_AUTO_DISMISS_MS);
      });

      expect(onDismiss).not.toHaveBeenCalled();
    });

    it('clears the timer when unmounted', () => {
      const { onDismiss, unmount } = renderToast();

      unmount();
      act(() => {
        vi.advanceTimersByTime(TOAST_AUTO_DISMISS_MS);
      });

      expect(onDismiss).not.toHaveBeenCalled();
    });
  });
});
