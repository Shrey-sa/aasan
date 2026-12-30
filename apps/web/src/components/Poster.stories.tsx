import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { Poster } from "./Poster";

const meta = {
  component: Poster,
  args: {
    title: "Three Sitars, One Night",
    category: "music",
    when: "Sun 14 Feb, 7:30 pm",
    where: "Kaveri Hall, Bengaluru",
    href: "/events/1",
  },
  decorators: [(Story) => <div className="w-72">{Story()}</div>],
} satisfies Meta<typeof Poster>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Music: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Three Sitars, One Night" })).toHaveAttribute(
      "href",
      "/events/1",
    );
  },
};

export const Comedy: Story = { args: { category: "comedy", title: "Nobody Asked" } };

export const Theatre: Story = { args: { category: "theatre", title: "The Last Tram" } };

export const Sports: Story = { args: { category: "sports", title: "Lakeside 5K" } };

export const Workshop: Story = { args: { category: "workshop", title: "Clay for Beginners" } };

/** How bright a colour looks, from 0 to 1, as WCAG defines it. */
function brightness(colour: string) {
  const [r = 0, g = 0, b = 0] = (colour.match(/[\d.]+/g) ?? []).map((part) => {
    const share = Number(part) / 255;
    return share <= 0.04045 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The automatic check cannot judge text that lies over a drawing, so we measure it. */
export const EveryCategory: Story = {
  render: (args) => (
    <div className="grid w-172 grid-cols-3 gap-4">
      {(["music", "comedy", "theatre", "sports", "workshop"] as const).map((category) => (
        <Poster key={category} {...args} category={category} title={category} />
      ))}
    </div>
  ),
  decorators: [],
  play: async ({ canvas }) => {
    const posters = canvas.getAllByRole("article");
    await expect(posters).toHaveLength(5);
    for (const poster of posters) {
      const { color, backgroundColor } = getComputedStyle(poster);
      const [dark = 0, light = 0] = [color, backgroundColor].map(brightness).sort((a, b) => a - b);
      await expect((light + 0.05) / (dark + 0.05), poster.innerText).toBeGreaterThanOrEqual(4.5);
    }
  },
};

const LONG =
  "An Unreasonably Long Evening of Songs, Stories and Unscheduled Interruptions by Everybody";

/** Nothing may be cut off, and no word may be split in two. */
export const OnAPhone: Story = {
  decorators: [
    () => (
      <div className="grid w-82 grid-cols-2 gap-4">
        <Poster {...meta.args} category="comedy" title="Nobody Asked" />
        <Poster {...meta.args} category="sports" title="Lakeside 5K" />
        <Poster {...meta.args} category="workshop" title="Clay for Beginners" />
        <Poster {...meta.args} category="theatre" title={LONG} />
      </div>
    ),
  ],
  play: async ({ canvas }) => {
    for (const poster of canvas.getAllByRole("article")) {
      const heading = poster.querySelector("h3") as HTMLElement;
      const text = document.createTreeWalker(heading, NodeFilter.SHOW_TEXT).nextNode() as Text;
      const frame = poster.getBoundingClientRect();
      for (const { 0: word, index } of text.data.matchAll(/\S+/g)) {
        const range = document.createRange();
        range.setStart(text, index);
        range.setEnd(text, index + word.length);
        const pieces = range.getClientRects();
        await expect(pieces, `"${word}" is on one line`).toHaveLength(1);
        await expect(range.getBoundingClientRect().right, word).toBeLessThanOrEqual(frame.right);
      }
      const details = (poster.querySelector("p") as HTMLElement).getBoundingClientRect();
      const title = document.createRange();
      title.selectNodeContents(heading);
      await expect(title.getBoundingClientRect().bottom).toBeLessThanOrEqual(details.top + 8);
      await expect(details.bottom).toBeLessThanOrEqual(frame.bottom);
    }
  },
};
