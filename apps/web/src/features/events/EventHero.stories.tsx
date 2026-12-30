import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { EventHero } from "./EventHero";

const event = {
  id: "1",
  title: "Three Sitars, One Night",
  category: "music",
  venue: { name: "Kaveri Hall", city: "Bengaluru", timezone: "Asia/Kolkata" },
  starts_at: "2027-02-14T14:00:00Z",
  starts_at_local: "2027-02-14T19:30:00",
  sales_open_at: "2027-01-15T04:30:00Z",
} as const;

const meta = {
  component: EventHero,
  args: { event, now: new Date("2027-01-10T00:00:00Z") },
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof EventHero>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Music: Story = {
  play: async ({ canvas }) => {
    await expect(
      canvas.getByRole("heading", { level: 1, name: "Three Sitars, One Night" }),
    ).toBeVisible();
    await expect(canvas.getByText("7:30 pm IST")).toBeVisible();
    await expect(canvas.getByText("Sunday 14 February 2027")).toBeVisible();
    await expect(canvas.getByText(/Tickets go on sale/)).toHaveTextContent(
      "Tickets go on sale on Fri 15 Jan, 10:00 am IST",
    );
    const time = canvas.getByRole("time");
    await expect(time).toHaveAttribute("datetime", "2027-02-14T14:00:00Z");
  },
};

export const OnSale: Story = {
  args: {
    event: { ...event, category: "comedy", title: "Nobody Asked" },
    now: new Date("2027-01-20T00:00:00Z"),
  },
  play: async ({ canvas }) => {
    await expect(canvas.getByText(/Tickets went on sale/)).toBeVisible();
  },
};

export const Over: Story = {
  args: {
    event: { ...event, category: "theatre", title: "The Last Tram" },
    now: new Date("2027-03-01T00:00:00Z"),
  },
  play: async ({ canvas }) => {
    await expect(canvas.getByText("This event is over.")).toBeVisible();
    await expect(canvas.queryByText(/on sale/)).toBeNull();
  },
};

export const Sports: Story = {
  args: { event: { ...event, category: "sports", title: "Lakeside 5K" } },
};

export const Workshop: Story = {
  args: { event: { ...event, category: "workshop", title: "Clay for Beginners" } },
};

/** The longest title that the API allows, on the narrowest phone. */
export const LongTitleOnAPhone: Story = {
  args: {
    event: {
      ...event,
      title:
        "An Unreasonably Long Evening of Songs, Stories and Interruptions by Everybody Who Came to See What the Noise Was All For",
    },
  },
  decorators: [(Story) => <div className="w-80">{Story()}</div>],
  play: async ({ canvas }) => {
    const heading = canvas.getByRole("heading", { level: 1 });
    await expect(heading.scrollWidth).toBeLessThanOrEqual(320);
    const time = canvas.getByRole("time").getBoundingClientRect();
    await expect(heading.getBoundingClientRect().bottom).toBeLessThanOrEqual(time.top + 1);
  },
};
