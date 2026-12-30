import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { getRouter } from "@storybook/nextjs-vite/navigation.mock";
import { expect, fn, userEvent, waitFor } from "storybook/test";

import { createBrowserApi } from "@/lib/api";
import { CurrentUserProvider } from "@/lib/current-user";

import { SignOutButton } from "./SignOutButton";

const send = fn<typeof fetch>();

const meta = {
  component: SignOutButton,
  decorators: [
    (Story) => (
      <CurrentUserProvider
        user={null}
        api={createBrowserApi({ csrfToken: "token", fetch: send, baseUrl: "http://aasan.test" })}
      >
        {Story()}
      </CurrentUserProvider>
    ),
  ],
} satisfies Meta<typeof SignOutButton>;

export default meta;
type Story = StoryObj<typeof meta>;

export const ThisBrowser: Story = {
  beforeEach: () => {
    send.mockResolvedValue(new Response(null, { status: 204 }));
    sessionStorage.setItem("aasan-draft:asha:new-event", "{}");
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Sign out" }));

    const request = send.mock.calls[0]?.[0] as Request;
    await expect(request.url).toBe("http://aasan.test/api/v1/auth/logout");
    await waitFor(() => expect(getRouter().replace).toHaveBeenCalledWith("/"));
    await expect(getRouter().refresh).toHaveBeenCalled();
    await expect(sessionStorage.getItem("aasan-draft:asha:new-event")).toBeNull();
  },
};

export const Failed: Story = {
  args: { everywhere: true },
  beforeEach: () => {
    send.mockRejectedValue(new TypeError("Failed to fetch"));
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Sign out of every browser" }));
    // Never pretend: the person may be on a shared computer.
    await expect(await canvas.findByRole("alert")).toHaveTextContent("You are still signed in");
    await expect(getRouter().replace).not.toHaveBeenCalled();
  },
};

export const AlreadySignedOut: Story = {
  beforeEach: () => {
    const error = { code: "not_signed_in", message: "Please sign in.", request_id: "req-1" };
    send.mockResolvedValue(Response.json({ error }, { status: 401 }));
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(getRouter().replace).toHaveBeenCalledWith("/"));
  },
};
