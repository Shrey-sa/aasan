"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useOptimistic, useTransition } from "react";

import { Button, buttonStyle } from "@/components/Button";
import { SelectField } from "@/components/Fields";
import { CATEGORY_NAMES, isCategory } from "@/lib/categories";
import { type EventFilters, hrefFor } from "@/lib/event-filters";

interface Props {
  cities: string[];
  filters: EventFilters;
}

/**
 * Changes the list as soon as something is chosen.
 *
 * It is also an ordinary form, so it works before, or without, JavaScript.
 */
export function EventFilterForm({ cities, filters }: Props) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();
  // Shows the new choice at once, while the server is still making the new list.
  const [chosen, setChosen] = useOptimistic(filters);

  function change(changes: Partial<EventFilters>) {
    startTransition(() => {
      setChosen({ ...chosen, ...changes, page: 1 });
      router.push(hrefFor(chosen, changes), { scroll: false });
    });
  }

  const { city, category, date } = chosen;
  const isKnown = cities.some((name) => name.toLowerCase() === city?.toLowerCase());
  const cityNames = city && !isKnown ? [city, ...cities] : cities;
  const shownCity = cityNames.find((name) => name.toLowerCase() === city?.toLowerCase());

  return (
    <form
      action="/"
      aria-label="Filters"
      aria-busy={isPending}
      className="flex flex-wrap items-end gap-4 pb-6 *:min-w-40"
    >
      <SelectField
        label="City"
        name="city"
        placeholder="Every city"
        options={cityNames.map((name) => ({ value: name, label: name }))}
        value={shownCity ?? ""}
        onChange={(event) => change({ city: event.target.value || undefined })}
      />
      <SelectField
        label="Kind of event"
        name="category"
        placeholder="Everything"
        options={Object.entries(CATEGORY_NAMES).map(([value, label]) => ({ value, label }))}
        value={category ?? ""}
        onChange={({ target }) =>
          change({ category: isCategory(target.value) ? target.value : undefined })
        }
      />
      {date && <input type="hidden" name="date" value={date} />}
      <noscript>
        <Button type="submit">Show events</Button>
      </noscript>
      {(city || category || date) && (
        <Link href="/" scroll={false} className={buttonStyle("secondary")}>
          Clear filters
        </Link>
      )}
    </form>
  );
}
