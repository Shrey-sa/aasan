import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { Pagination } from "./Pagination";

const meta = {
  component: Pagination,
  args: { page: 5, pageCount: 20, hrefFor: (page: number) => `/events?page=${page}` },
} satisfies Meta<typeof Pagination>;

export default meta;
type Story = StoryObj<typeof meta>;

const names = (links: HTMLElement[]) => links.map((link) => link.getAttribute("aria-label"));

export const Middle: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("link", { name: "Page 5" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    await expect(canvas.getAllByRole("link", { current: "page" })).toHaveLength(1);
    await expect(names(canvas.getAllByRole("link"))).toEqual([
      "Previous page",
      "Page 1",
      "Page 4",
      "Page 5",
      "Page 6",
      "Page 20",
      "Next page",
    ]);
    await expect(canvas.getByRole("link", { name: "Next page" })).toHaveAttribute(
      "href",
      "/events?page=6",
    );
  },
};

export const FirstPage: Story = {
  args: { page: 1, pageCount: 3 },
  play: async ({ canvas }) => {
    await expect(names(canvas.getAllByRole("link"))).toEqual([
      "Page 1",
      "Page 2",
      "Page 3",
      "Next page",
    ]);
  },
};

export const LastPage: Story = {
  args: { page: 3, pageCount: 3 },
  play: async ({ canvas }) => {
    await expect(canvas.queryByRole("link", { name: "Next page" })).toBeNull();
  },
};

export const OnlyOnePage: Story = {
  args: { page: 1, pageCount: 1 },
  play: async ({ canvas }) => {
    await expect(canvas.queryByRole("navigation")).toBeNull();
  },
};
