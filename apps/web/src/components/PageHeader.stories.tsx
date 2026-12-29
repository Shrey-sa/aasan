import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { Button } from "./Button";
import { PageHeader } from "./PageHeader";

const meta = {
  component: PageHeader,
  args: { title: "Your events" },
} satisfies Meta<typeof PageHeader>;

export default meta;
type Story = StoryObj<typeof meta>;

export const TitleOnly: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("heading", { level: 1, name: "Your events" })).toBeVisible();
  },
};

export const WithAction: Story = {
  args: {
    description: "Drafts are visible only to you.",
    actions: <Button>Create an event</Button>,
  },
};
