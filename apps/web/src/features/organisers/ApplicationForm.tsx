"use client";

import { useRouter } from "next/navigation";

import { TextField } from "@/components/Fields";
import { ApiForm } from "@/features/forms/ApiForm";
import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";

import { applicationSchema } from "./schemas";

/** Applies to be an organiser, or again after a rejection. */
export function ApplicationForm({ name = "" }: { name?: string | undefined }) {
  const api = useApi();
  const router = useRouter();

  return (
    <ApiForm
      form="organiser-application"
      schema={applicationSchema}
      initial={{ name }}
      submitLabel="Apply"
      onSubmit={async (application) => {
        await read(api.POST("/api/v1/organisers", { body: application }));
        router.refresh();
      }}
    >
      {(field) => (
        <TextField
          label="Name of your organisation"
          hint="Use the name that people know you by."
          autoComplete="organization"
          {...field("name")}
        />
      )}
    </ApiForm>
  );
}
