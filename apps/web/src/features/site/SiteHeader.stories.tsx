import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { SiteHeader } from "./SiteHeader";

const meta = {
  component: SiteHeader,
  args: { user: null },
  parameters: { nextjs: { navigation: { pathname: "/events/1" } } },
} satisfies Meta<typeof SiteHeader>;

export default meta;
type Story = StoryObj<typeof meta>;

const asha = {
  user_id: "1",
  email: "asha@example.com",
  display_name: "Asha",
  csrf_token: "token",
  organiser: null,
};

export const SignedOut: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/api/v1/auth/login?return_to=%2Fevents%2F1",
    );
  },
};

export const Customer: Story = {
  args: { user: { ...asha, roles: ["customer"] } },
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Asha" })).toBeVisible();
    await expect(canvas.queryByRole("link", { name: "Applications" })).toBeNull();
    await expect(canvas.queryByRole("link", { name: "Sign in" })).toBeNull();
  },
};

export const OrganiserAndAdmin: Story = {
  args: { user: { ...asha, roles: ["admin", "customer", "organiser"] } },
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Your events" })).toBeVisible();
    await expect(canvas.getByRole("link", { name: "Applications" })).toBeVisible();
  },
};
