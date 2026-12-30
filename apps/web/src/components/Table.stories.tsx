import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { StatusBadge } from "./StatusBadge";
import { Table } from "./Table";

interface Row {
  id: string;
  title: string;
  starts: string;
  status: "draft" | "published" | "cancelled";
}

const rows: Row[] = [
  { id: "1", title: "Three Sitars, One Night", starts: "Sun 14 Feb, 7:30 pm", status: "published" },
  { id: "2", title: "Clay for Beginners", starts: "Tue 16 Feb, 6:00 pm", status: "draft" },
  { id: "3", title: "The Last Tram", starts: "Fri 12 Feb, 8:00 pm", status: "cancelled" },
];

const meta = {
  component: Table<Row>,
  args: {
    caption: "Your events",
    rows,
    rowKey: (row) => row.id,
    columns: [
      { header: "Event", cell: (row) => row.title },
      { header: "Starts", cell: (row) => row.starts },
      { header: "Status", cell: (row) => <StatusBadge status={row.status} /> },
    ],
  },
} satisfies Meta<typeof Table<Row>>;

export default meta;

export const WithRows: StoryObj<typeof meta> = {
  play: async ({ canvas }) => {
    await expect(canvas.getByRole("table", { name: "Your events" })).toBeVisible();
    await expect(canvas.getAllByRole("columnheader")).toHaveLength(3);
    await expect(canvas.getAllByRole("row")).toHaveLength(4);
  },
};

export const OnAPhone: StoryObj<typeof meta> = {
  render: (args) => (
    <div className="w-72">
      <Table {...args} />
    </div>
  ),
  play: async ({ canvas }) => {
    // Too wide for the screen, so it scrolls, and the keyboard can scroll it too.
    await expect(canvas.getByRole("region", { name: "Your events" })).toHaveAttribute(
      "tabindex",
      "0",
    );
  },
};
