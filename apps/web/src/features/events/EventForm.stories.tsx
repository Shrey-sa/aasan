import type { Meta, StoryObj } from "@storybook/nextjs-vite";
import { expect, fn, userEvent, waitFor } from "storybook/test";

import { ApiError } from "@/lib/api";
import { CurrentUserProvider } from "@/lib/current-user";

import { EventForm } from "./EventForm";

const venues = [
  { id: "0b8f2f0e-5c43-4b52-9a55-2f1d7f4d5a10", name: "Kaveri Hall", city: "Bengaluru" },
  { id: "1c9f2f0e-5c43-4b52-9a55-2f1d7f4d5a11", name: "The Basement", city: "Mumbai" },
];

const ravi = {
  user_id: "ravi",
  email: "ravi@example.com",
  display_name: "Ravi",
  roles: ["organiser" as const],
  csrf_token: "token",
  organiser: null,
};

const meta = {
  component: EventForm,
  args: { form: "new-event", venues, submitLabel: "Save draft", onSubmit: fn(async () => {}) },
  parameters: { nextjs: { navigation: { pathname: "/organiser/events/new" } } },
  decorators: [(Story) => <CurrentUserProvider user={ravi}>{Story()}</CurrentUserProvider>],
  beforeEach: () => sessionStorage.clear(),
} satisfies Meta<typeof EventForm>;

export default meta;
type Story = StoryObj<typeof meta>;
type Canvas = Parameters<NonNullable<Story["play"]>>[0]["canvas"];

async function fillIn(canvas: Canvas) {
  await userEvent.type(canvas.getByLabelText("Title"), "Three Sitars, One Night");
  await userEvent.type(canvas.getByLabelText("Description"), "Three players.");
  await userEvent.selectOptions(canvas.getByLabelText("Kind of event"), "music");
  await userEvent.selectOptions(canvas.getByLabelText("Venue"), "Kaveri Hall, Bengaluru");
  await userEvent.type(canvas.getByLabelText("Starts"), "2027-02-14T19:30");
  await userEvent.type(canvas.getByLabelText("Sales open"), "2027-01-15T10:00");
}

const save = (canvas: Canvas) => canvas.getByRole("button", { name: "Save draft" });

export const Empty: Story = {
  play: async ({ args, canvas, step }) => {
    await step("Shows errors beside fields, and goes to the first one", async () => {
      await userEvent.click(save(canvas));
      const title = canvas.getByLabelText("Title");
      await waitFor(() => expect(title).toHaveAccessibleDescription(/Use at least 3 characters/));
      await expect(title).toHaveFocus();
      await expect(canvas.getByLabelText("Venue")).toHaveAccessibleDescription(/Choose a venue/);
      await expect(args.onSubmit).not.toHaveBeenCalled();
    });

    await step("A problem goes away as soon as it is solved", async () => {
      await userEvent.type(canvas.getByLabelText("Title"), "Jazz");
      await waitFor(() => expect(canvas.getByLabelText("Title")).toBeValid());
    });
  },
};

export const DoubleClick: Story = {
  args: { onSubmit: fn(() => new Promise<void>((resolve) => setTimeout(resolve, 100))) },
  play: async ({ args, canvas }) => {
    await fillIn(canvas);
    // Both clicks come before React can draw the button as busy.
    save(canvas).click();
    save(canvas).click();
    await waitFor(() => expect(args.onSubmit).toHaveBeenCalled());
    // Also after the answer, while the next page is still loading.
    await new Promise((resolve) => setTimeout(resolve, 200));
    await userEvent.click(save(canvas));
    await expect(args.onSubmit).toHaveBeenCalledOnce();
    await expect(args.onSubmit).toHaveBeenCalledWith({
      title: "Three Sitars, One Night",
      description: "Three players.",
      category: "music",
      venue_id: venues[0]?.id,
      starts_at_local: "2027-02-14T19:30",
      sales_open_at_local: "2027-01-15T10:00",
    });
  },
};

const refuse = (problem: Partial<ConstructorParameters<typeof ApiError>[0]>) =>
  fn(async () => {
    throw new ApiError({ status: 422, code: "invalid_input", message: "Not valid.", ...problem });
  });

export const ApiFindsAProblem: Story = {
  args: { onSubmit: refuse({ fields: { venue_id: "Choose one of your own venues" } }) },
  play: async ({ args, canvas }) => {
    await fillIn(canvas);
    await userEvent.click(save(canvas));
    const venue = canvas.getByLabelText("Venue");
    await waitFor(() => expect(venue).toHaveAccessibleDescription(/Choose one of your own venues/));
    await expect(venue).toHaveFocus();
    await expect(canvas.queryByRole("alert")).toBeNull();
    // It can be sent again after a change.
    await userEvent.selectOptions(venue, "The Basement, Mumbai");
    await userEvent.click(save(canvas));
    await waitFor(() => expect(args.onSubmit).toHaveBeenCalledTimes(2));
  },
};

export const ApiRefuses: Story = {
  args: {
    onSubmit: refuse({
      status: 500,
      code: "internal_error",
      message: "Try later.",
      requestId: "7ea2",
    }),
  },
  play: async ({ canvas }) => {
    await fillIn(canvas);
    await userEvent.click(save(canvas));
    const alert = await canvas.findByRole("alert");
    await expect(alert).toHaveTextContent("Try later.");
    await expect(alert).toHaveTextContent("7ea2");
    await expect(canvas.getByLabelText("Title")).toHaveValue("Three Sitars, One Night");
  },
};

export const SessionEnds: Story = {
  args: { onSubmit: refuse({ status: 401, code: "not_signed_in", message: "Please sign in." }) },
  play: async ({ canvas }) => {
    await fillIn(canvas);
    await userEvent.click(save(canvas));
    await expect(await canvas.findByRole("alert")).toHaveTextContent("What you typed is kept");
    await expect(canvas.getByRole("link", { name: "Sign in again" })).toHaveAttribute(
      "href",
      "/api/v1/auth/login?return_to=%2Forganiser%2Fevents%2Fnew",
    );
    await expect(sessionStorage.length).toBe(1);
  },
};

/** They signed in again in another tab, so this page holds the old secret for changes. */
export const SignedInElsewhere: Story = {
  args: { onSubmit: refuse({ status: 403, code: "csrf_failed", message: "Reload the page." }) },
  play: async ({ canvas }) => {
    await fillIn(canvas);
    await userEvent.click(save(canvas));
    // Reloading would lose the text, so it is kept here too.
    await expect(await canvas.findByRole("alert")).toHaveTextContent("What you typed is kept");
  },
};

/** The same page after signing in again. */
export const AfterSigningInAgain: Story = {
  beforeEach: () => {
    const typed = { title: "Typed before", description: "Long text", category: "comedy" };
    sessionStorage.setItem("aasan-draft:ravi:new-event", JSON.stringify(typed));
  },
  play: async ({ canvas }) => {
    await waitFor(() => expect(canvas.getByLabelText("Title")).toHaveValue("Typed before"));
    await expect(canvas.getByLabelText("Description")).toHaveValue("Long text");
    await expect(canvas.getByLabelText("Kind of event")).toHaveValue("comedy");
    await expect(canvas.getByText(/We kept what you typed/)).toBeVisible();
    await expect(sessionStorage.length).toBe(0);
  },
};

export const Published: Story = {
  args: {
    form: "event-1",
    submitLabel: "Save changes",
    doneMessage: "Saved",
    isPublished: true,
    initial: {
      title: "Three Sitars, One Night",
      description: "Three players.",
      category: "music",
      venue_id: venues[0]?.id ?? "",
      starts_at_local: "2027-02-14T19:30",
      sales_open_at_local: "2027-01-15T10:00",
    },
  },
  play: async ({ args, canvas }) => {
    await expect(canvas.getByLabelText("Title")).toHaveValue("Three Sitars, One Night");
    await expect(canvas.queryByLabelText("Venue")).toBeNull();
    await expect(canvas.queryByLabelText("Starts")).toBeNull();

    const button = canvas.getByRole("button", { name: "Save changes" });
    await userEvent.click(button);
    await expect(await canvas.findByText("Saved")).toBeVisible();
    await userEvent.click(button); // Nothing changed since then.
    await expect(args.onSubmit).toHaveBeenCalledOnce();

    await userEvent.type(canvas.getByLabelText("Title"), "!");
    await expect(canvas.queryByText("Saved")).toBeNull();
    await userEvent.click(button);
    await waitFor(() => expect(args.onSubmit).toHaveBeenCalledTimes(2));
  },
};

/** A problem with something that this form does not show must not disappear. */
export const ProblemElsewhere: Story = {
  args: {
    ...Published.args,
    onSubmit: refuse({ message: "Some details are not valid.", fields: { venue_id: "Gone" } }),
  },
  play: async ({ canvas }) => {
    await userEvent.click(canvas.getByRole("button", { name: "Save changes" }));
    await expect(await canvas.findByRole("alert")).toHaveTextContent("Some details are not valid.");
  },
};
