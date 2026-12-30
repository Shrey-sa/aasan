import type { Meta, StoryObj } from "@storybook/nextjs-vite";

import { StatusBadge } from "./StatusBadge";

const meta = { component: StatusBadge, args: { status: "draft" } } satisfies Meta<
  typeof StatusBadge
>;

export default meta;

export const All: StoryObj<typeof meta> = {
  render: () => (
    <div className="flex flex-wrap gap-6">
      {(["draft", "published", "cancelled", "pending", "approved", "rejected"] as const).map(
        (status) => (
          <StatusBadge key={status} status={status} />
        ),
      )}
    </div>
  ),
};
