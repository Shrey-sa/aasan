import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect, fn, userEvent } from "storybook/test";

import { Button } from "./Button";
import { EmptyState, ErrorState, Loading, Skeleton } from "./Feedback";

const meta = { title: "Feedback" } satisfies Meta;

export default meta;
type Story = StoryObj<typeof meta>;

export const Empty: Story = {
  render: () => (
    <EmptyState title="You have no events yet" action={<Button>Create an event</Button>}>
      Add a venue first, then create your first event.
    </EmptyState>
  ),
};

const retry = fn();

export const Failed: Story = {
  render: () => (
    <ErrorState title="The events could not be loaded" requestId="7ea2ee96aee5" onRetry={retry}>
      Aasan’s server did not answer.
    </ErrorState>
  ),
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("alert")).toHaveTextContent("7ea2ee96aee5");
    await userEvent.click(canvas.getByRole("button", { name: "Try again" }));
    await expect(retry).toHaveBeenCalledOnce();
  },
};

export const StillLoading: Story = {
  render: () => (
    <Loading label="Loading events">
      <div className="grid grid-cols-3 gap-4">
        <Skeleton className="aspect-3/4" />
        <Skeleton className="aspect-3/4" />
        <Skeleton className="aspect-3/4" />
      </div>
    </Loading>
  ),
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("status")).toHaveTextContent("Loading events");
  },
};
