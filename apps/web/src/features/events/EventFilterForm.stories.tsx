import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { getRouter } from "@storybook/nextjs-vite/navigation.mock";
import { expect, userEvent, waitFor } from "storybook/test";

import { EventFilterForm } from "./EventFilterForm";

const meta = {
  component: EventFilterForm,
  args: { cities: ["Delhi", "Mumbai"], filters: { page: 1 } },
} satisfies Meta<typeof EventFilterForm>;

export default meta;
type Story = StoryObj<typeof meta>;

export const NothingChosen: Story = {
  play: async ({ canvas }) => {
    await expect(canvas.getByLabelText("City")).toHaveValue("");
    await expect(canvas.getByLabelText("Kind of event")).toHaveValue("");
    await expect(canvas.queryByRole("link", { name: "Clear filters" })).toBeNull();
  },
};

export const Choosing: Story = {
  args: { filters: { category: "music", date: "2027-02-14", page: 3 } },
  play: async ({ canvas }) => {
    const city = canvas.getByLabelText("City");
    await userEvent.selectOptions(city, "Mumbai");
    // The day stays, and the list starts again at page 1.
    await waitFor(() =>
      expect(getRouter().push).toHaveBeenCalledWith(
        "/?city=Mumbai&category=music&date=2027-02-14",
        { scroll: false },
      ),
    );
    await expect(city).toHaveFocus();
    await expect(canvas.getByRole("link", { name: "Clear filters" })).toHaveAttribute("href", "/");
  },
};

/** A shared address may name a city that has nothing on any more. */
export const CityThatIsGone: Story = {
  args: { filters: { city: "Agra", page: 1 } },
  play: async ({ canvas }) => {
    await expect(canvas.getByLabelText("City")).toHaveValue("Agra");
  },
};
