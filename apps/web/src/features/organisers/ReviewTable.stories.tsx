import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { getRouter } from "@storybook/nextjs-vite/navigation.mock";
import { expect, fn, screen, userEvent, waitFor } from "storybook/test";

import { createBrowserApi } from "@/lib/api";
import { CurrentUserProvider } from "@/lib/current-user";

import { ReviewTable } from "./ReviewTable";

const send = fn<typeof fetch>();

const meta = {
  component: ReviewTable,
  args: {
    applications: [
      {
        id: "1",
        name: "Blue Frog Nights",
        status: "pending",
        created_at: "2027-01-04T09:00:00Z",
        decision_reason: null,
        applicant: { display_name: "Ravi", email: "ravi@example.com" },
      },
      {
        id: "2",
        name: "Mitti Studio",
        status: "pending",
        created_at: "2027-01-05T09:00:00Z",
        decision_reason: null,
        applicant: { display_name: "Asha", email: "asha@example.com" },
      },
    ],
  },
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
  beforeEach: () => {
    send.mockImplementation(async () => Response.json({}));
  },
} satisfies Meta<typeof ReviewTable>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Approve: Story = {
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Approve Blue Frog Nights" }));
    const dialog = await screen.findByRole("dialog", { name: "Approve Blue Frog Nights?" });
    await expect(dialog).toHaveTextContent("one-time code");
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(getRouter().refresh).toHaveBeenCalled());
    await expect((send.mock.calls[0]?.[0] as Request).url).toBe(
      "http://aasan.test/api/v1/admin/organisers/1/approve",
    );
  },
};

/** Reject requires a reason: the person who applied will read it. */
export const Reject: Story = {
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Reject Mitti Studio" }));
    const dialog = await screen.findByRole("dialog", { name: "Reject Mitti Studio?" });
    const confirm = screen.getByRole("button", { name: "Reject" });
    await userEvent.click(confirm);

    const reason = screen.getByLabelText("Reason");
    await waitFor(() => expect(reason).toHaveFocus());
    await expect(reason).toBeInvalid();
    await expect(dialog).toBeVisible();
    await expect(send).not.toHaveBeenCalled();

    await userEvent.type(reason, "Please add your address");
    await userEvent.click(confirm);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const request = send.mock.calls[0]?.[0] as Request;
    await expect(request.url).toBe("http://aasan.test/api/v1/admin/organisers/2/reject");
    await expect(await request.clone().json()).toEqual({ reason: "Please add your address" });
  },
};
