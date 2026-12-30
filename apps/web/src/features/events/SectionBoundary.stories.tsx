import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { ApiError } from "@/lib/api";

import { FiltersBoundary, OptionalBoundary, SectionBoundary } from "./SectionBoundary";

function Broken(): never {
  throw new ApiError({ status: 500, code: "internal_error", message: "", requestId: "7ea2ee96" });
}

const meta = { title: "Features/SectionBoundary" } satisfies Meta;

export default meta;

export const OnePartFails: StoryObj<typeof meta> = {
  render: () => (
    <div className="grid gap-6">
      <p>The rest of the page still works.</p>
      <FiltersBoundary>
        <Broken />
      </FiltersBoundary>
      <SectionBoundary title="The events could not be loaded">
        <Broken />
      </SectionBoundary>
      <OptionalBoundary>
        <Broken />
      </OptionalBoundary>
    </div>
  ),
  play: async ({ canvas }) => {
    await expect(canvas.getByText("The rest of the page still works.")).toBeVisible();
    await expect(canvas.getByRole("alert")).toHaveTextContent("7ea2ee96");
    // One for the filters and one for the list.
    await expect(canvas.getAllByRole("button", { name: "Try again" })).toHaveLength(2);
  },
};
