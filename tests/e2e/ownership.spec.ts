import { expect, test } from "@playwright/test";

import { sessionOf } from "./people";

test.use({ storageState: sessionOf("organiser") });

test("organiser cannot open another's event", async ({ page, request }) => {
  const { items } = (await (await request.get("/api/v1/events")).json()) as {
    items: { id: string }[];
  };
  // Every event that people can see belongs to other organisers.
  const id = items[0]?.id ?? "";
  expect(id).not.toBe("");
  const theirs = `/api/v1/organiser/events/${id}`;

  // First prove that this person is an organiser, so that a refusal is about the event.
  expect((await request.get("/api/v1/organiser/events")).status()).toBe(200);
  const me = (await (await request.get("/api/v1/me")).json()) as { csrf_token: string };
  const headers = { "X-CSRF-Token": me.csrf_token };

  await test.step("Through the API", async () => {
    const answers = [
      await request.get(theirs),
      await request.patch(theirs, { headers, data: { title: "Mine now" } }),
      await request.post(`${theirs}/publish`, { headers }),
      await request.post(`${theirs}/cancel`, { headers }),
    ];
    // "Not found", because "forbidden" would tell them that the event exists.
    expect(answers.map((answer) => answer.status())).toEqual([404, 404, 404, 404]);
  });

  await test.step("In the browser", async () => {
    expect((await page.goto(`/organiser/events/${id}`))?.status()).toBe(404);
    await expect(page.getByRole("button", { name: "Cancel event" })).toHaveCount(0);
  });

  await test.step("Nothing changed", async () => {
    expect((await request.get(`/api/v1/events/${id}`)).status()).toBe(200);
  });
});
