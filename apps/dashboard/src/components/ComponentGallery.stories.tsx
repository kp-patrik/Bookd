import type { Meta, StoryObj } from '@storybook/react-vite';
import { ComponentGallery } from './ComponentGallery';

const meta = {
  title: 'Bookd/Component gallery',
  component: ComponentGallery,
  parameters: { layout: 'fullscreen' },
} satisfies Meta<typeof ComponentGallery>;

export default meta;
type Story = StoryObj<typeof meta>;

export const AllComponents: Story = {};
