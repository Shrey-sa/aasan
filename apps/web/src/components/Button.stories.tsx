import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect, fn, userEvent } from "storybook/test";

import { Button } from "./Button";

const meta = {
  component: Button,
  args: { children: "Publish event", onClick: fn() },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Primary: Story = {
  play: async ({ args, canvas }) => {
    await userEvent.click(canvas.getByRole("button"));
    await expect(args.onClick).toHaveBeenCalledOnce();
  },
};

export const Secondary: Story = { args: { variant: "secondary", children: "Save draft" } };

export const Danger: Story = { args: { variant: "danger", children: "Cancel event" } };

export const Busy: Story = {
  args: { busy: true },
  play: async ({ args, canvas }) => {
    const button = canvas.getByRole("button", { name: "Publish event" });
    await userEvent.click(button);
    await expect(args.onClick).not.toHaveBeenCalled();
    // It keeps the focus, so that keyboard users do not lose their place.
    await expect(button).toHaveFocus();
    await expect(button).toHaveAttribute("aria-busy", "true");
  },
};

export const Disabled: Story = { args: { disabled: true } };
