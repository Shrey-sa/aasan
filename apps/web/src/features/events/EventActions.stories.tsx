import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { getRouter } from "@storybook/nextjs-vite/navigation.mock";
import { expect, fn, screen, userEvent, waitFor } from "storybook/test";

import { createBrowserApi } from "@/lib/api";
import { CurrentUserProvider } from "@/lib/current-user";

import { EventActions } from "./EventActions";

const send = fn<typeof fetch>();

const meta = {
  component: EventActions,
  args: { id: "1", title: "Three Sitars, One Night", status: "draft" },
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
} satisfies Meta<typeof EventActions>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Publish: Story = {
  beforeEach: () => {
    send.mockImplementation(async () => Response.json({}));
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Publish" }));
    const dialog = await screen.findByRole("dialog", { name: /Publish “Three Sitars, One Night”/ });
    await expect(dialog).toHaveTextContent(
      "the venue, times and kind of event can no longer change",
    );
    await expect(send).not.toHaveBeenCalled();

    await userEvent.dblClick(screen.getByRole("button", { name: "Publish event" }));
    await waitFor(() => expect(getRouter().refresh).toHaveBeenCalled());
    await expect(send).toHaveBeenCalledOnce();
    const request = send.mock.calls[0]?.[0] as Request;
    await expect(request.url).toBe("http://aasan.test/api/v1/organiser/events/1/publish");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  },
};

export const PublishFails: Story = {
  beforeEach: () => {
    const error = { code: "event_in_past", message: "Choose a later time.", request_id: "r" };
    send.mockImplementation(async () => Response.json({ error }, { status: 409 }));
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Publish" }));
    await userEvent.click(await screen.findByRole("button", { name: "Publish event" }));
    await expect(await screen.findByRole("alert")).toHaveTextContent("Choose a later time.");
    await expect(screen.getByRole("dialog")).toBeVisible();
  },
};

export const AlreadyPublished: Story = {
  args: { status: "published" },
  play: async ({ canvas }) => {
    await expect(canvas.queryByRole("button", { name: "Publish" })).toBeNull();
    await expect(canvas.getByRole("button", { name: "Cancel event" })).toBeVisible();
    await expect(canvas.getByRole("link", { name: "See its page" })).toHaveAttribute(
      "href",
      "/events/1",
    );
  },
};

export const Cancelled: Story = {
  args: { status: "cancelled" },
  play: async ({ canvas }) => {
    await expect(canvas.queryByRole("button")).toBeNull();
  },
};
