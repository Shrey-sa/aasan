import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect } from "storybook/test";

import { DateTimeField, SelectField, TextAreaField, TextField } from "./Fields";

const meta = { title: "Fields" } satisfies Meta;

export default meta;
type Story = StoryObj<typeof meta>;

const venues = [
  { value: "1", label: "Kaveri Hall, Bengaluru" },
  { value: "2", label: "Studio Nine, Mumbai" },
];

export const Normal: Story = {
  render: () => (
    <div className="grid max-w-xl gap-7">
      <TextField label="Title" hint="3 to 120 characters" defaultValue="Three Sitars, One Night" />
      <TextAreaField label="Description" defaultValue="Three players share one stage." />
      <SelectField label="Venue" placeholder="Choose a venue" options={venues} defaultValue="" />
      <DateTimeField
        label="Starts"
        hint="The time on the clock in Bengaluru"
        defaultValue="2027-02-14T19:30"
      />
    </div>
  ),
  play: async ({ canvas }) => {
    await expect(canvas.getByLabelText("Title")).toHaveAccessibleDescription("3 to 120 characters");
    await expect(canvas.getByLabelText("Starts")).toHaveValue("2027-02-14T19:30");
  },
};

export const WithErrors: Story = {
  render: () => (
    <div className="grid max-w-xl gap-7">
      <TextField label="Title" hint="3 to 120 characters" error="Give the event a title" />
      <TextAreaField label="Description" error="Say what people will see" />
      <SelectField label="Venue" options={venues} error="Choose one of your own venues" />
      <DateTimeField label="Starts" error="This time does not exist in London" />
    </div>
  ),
  play: async ({ canvas }) => {
    const title = canvas.getByLabelText("Title");
    await expect(title).toBeInvalid();
    // Both are read out, the problem first.
    await expect(title).toHaveAccessibleDescription("Give the event a title 3 to 120 characters");
    await expect(canvas.getByLabelText("Venue")).toBeInvalid();
  },
};

export const Disabled: Story = {
  render: () => (
    <div className="grid max-w-xl gap-7">
      <TextField label="Title" defaultValue="Three Sitars, One Night" disabled />
      <SelectField label="Venue" options={venues} disabled />
    </div>
  ),
};
