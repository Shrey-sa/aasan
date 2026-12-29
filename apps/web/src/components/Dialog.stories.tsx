import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { useState } from "react";
import { expect, fn, screen, userEvent, waitFor } from "storybook/test";

import { Button } from "./Button";
import { Dialog } from "./Dialog";

const meta = {
  component: Dialog,
  args: {
    open: false,
    title: "Publish this event?",
    onClose: fn(),
    children: "After publishing, only the title and description can change.",
  },
} satisfies Meta<typeof Dialog>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Confirm: Story = {
  render: function Render(args) {
    const [open, setOpen] = useState(false);
    const close = () => {
      setOpen(false);
      args.onClose();
    };
    return (
      <>
        <Button onClick={() => setOpen(true)}>Publish</Button>
        <Dialog
          {...args}
          open={open}
          onClose={close}
          actions={
            <>
              <Button variant="secondary" onClick={close}>
                Keep as draft
              </Button>
              <Button onClick={close}>Publish event</Button>
            </>
          }
        />
      </>
    );
  },
  play: async ({ args, canvas, step }) => {
    const opener = canvas.getByRole("button", { name: "Publish" });

    await step("Focus stays inside while it is open", async () => {
      await userEvent.click(opener);
      const dialog = await screen.findByRole("dialog", { name: "Publish this event?" });
      for (let i = 0; i < 5; i++) {
        await userEvent.tab();
        const focused = document.activeElement;
        await expect(focused === document.body || dialog.contains(focused)).toBe(true);
      }
      // The page behind it cannot be reached at all.
      opener.focus();
      await expect(opener).not.toHaveFocus();
    });

    await step("Closing it returns focus to the button that opened it", async () => {
      await userEvent.click(screen.getByRole("button", { name: "Keep as draft" }));
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      await expect(opener).toHaveFocus();
      await expect(args.onClose).toHaveBeenCalledOnce();
    });
  },
};

export const Open: Story = {
  args: { open: true, actions: <Button>Publish event</Button> },
  play: async ({ args }) => {
    const dialog = await screen.findByRole<HTMLDialogElement>("dialog");
    // What the browser does when somebody presses Escape.
    dialog.dispatchEvent(new Event("cancel", { cancelable: true }));
    await waitFor(() => expect(args.onClose).toHaveBeenCalledOnce());
  },
};
