import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { DateStrip } from "./DateStrip";

const days = Array.from({ length: 24 }, (_, i) => {
  const date = new Date(Date.UTC(2027, 0, 26 + i)).toISOString().slice(0, 10);
  return { date, count: (i % 4) + 1, href: `/?date=${date}` };
});

const meta = {
  component: DateStrip,
  args: { days, allDaysHref: "/?city=Mumbai" },
} satisfies Meta<typeof DateStrip>;

export default meta;
type Story = StoryObj<typeof meta>;

export const NothingChosen: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Any day" })).toHaveAttribute(
      "aria-current",
      "true",
    );
    await expect(
      canvas.getByRole("link", { name: "Tuesday 26 January 2027, 1 event" }),
    ).toHaveAttribute("href", "/?date=2027-01-26");
    await expect(
      canvas.getByRole("link", { name: "Wednesday 27 January 2027, 2 events" }),
    ).not.toHaveAttribute("aria-current");
  },
};

export const LaterDayChosenOnAPhone: Story = {
  args: { chosen: "2027-02-14" },
  decorators: [(Story) => <div className="w-80">{Story()}</div>],
  play: async ({ canvas }) => {
    const chosen = canvas.getByRole("link", { name: /Sunday 14 February 2027/ });
    await expect(chosen).toHaveAttribute("aria-current", "date");
    // It is far to the right, so the strip scrolls to it.
    const strip = canvas.getByRole("navigation").getBoundingClientRect();
    const { left, right } = chosen.getBoundingClientRect();
    await expect(left).toBeGreaterThanOrEqual(strip.left);
    await expect(right).toBeLessThanOrEqual(strip.right);
    await expect(document.documentElement.scrollTop).toBe(0);
  },
};
