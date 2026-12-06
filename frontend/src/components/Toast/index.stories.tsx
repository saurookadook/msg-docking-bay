import type { Meta, StoryObj } from '@storybook/react-vite';
import { useCallback, useState } from 'react';
import { fn } from 'storybook/test';

import { HANGAR_GATE_MESSAGES } from '@/constants';

import { Toast } from '.';

const meta = {
  title: 'Components/Toast',
  component: Toast,
  args: {
    children: 'Hangar view for this bay is offline — showing wiki view.',
    isOpen: true,
    onDismiss: fn(),
  },
} satisfies Meta<typeof Toast>;

export default meta;

type Story = StoryObj<typeof meta>;

/** @description Pinned bottom-right; it calls `onDismiss` after 8 s or from its button. */
export const Default: Story = {};

export const Warning: Story = {
  args: { children: HANGAR_GATE_MESSAGES['reduced-motion'], tone: 'warning' },
};

/** @description Open it from the button; it closes itself after 3 s. */
export const Interactive: Story = {
  args: { autoDismissMs: 3000, isOpen: false, tone: 'warning' },
  render: function InteractiveToast(args) {
    const [isOpen, setIsOpen] = useState(false);
    const { onDismiss } = args;
    const handleDismiss = useCallback(() => {
      setIsOpen(false);
      onDismiss();
    }, [onDismiss]);

    function handleOpenClick() {
      setIsOpen(true);
    }

    return (
      <>
        <button onClick={handleOpenClick} type="button">
          Open toast
        </button>
        <Toast {...args} isOpen={isOpen} onDismiss={handleDismiss} />
      </>
    );
  },
};
