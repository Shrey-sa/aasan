import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { getRouter } from "@storybook/nextjs-vite/navigation.mock";
import { expect, fn, userEvent, waitFor } from "storybook/test";

import { createBrowserApi } from "@/lib/api";
import { CurrentUserProvider } from "@/lib/current-user";

import { VenueForm } from "./VenueForm";

const send = fn<typeof fetch>();

const meta = {
  component: VenueForm,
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
} satisfies Meta<typeof VenueForm>;

export default meta;
type Story = StoryObj<typeof meta>;

export const AddTwo: Story = {
  beforeEach: () => {
    send.mockImplementation(async () => Response.json({}, { status: 201 }));
  },
  play: async ({ canvas }) => {
    for (const name of ["Kaveri Hall", "The Basement"]) {
      await userEvent.type(canvas.getByLabelText("Name"), name);
      await userEvent.type(canvas.getByLabelText("City"), "Bengaluru");
      await userEvent.selectOptions(canvas.getByLabelText("Time zone"), "Asia/Kolkata");
      await userEvent.click(canvas.getByRole("button", { name: "Add venue" }));

      await expect(await canvas.findByText(`Added ${name}`)).toBeVisible();
      await waitFor(() => expect(canvas.getByLabelText("Name")).toHaveValue(""));
    }
    const request = send.mock.calls[1]?.[0] as Request;
    await expect(await request.clone().json()).toEqual({
      name: "The Basement",
      city: "Bengaluru",
      timezone: "Asia/Kolkata",
    });
    await expect(getRouter().refresh).toHaveBeenCalledTimes(2);
  },
};
