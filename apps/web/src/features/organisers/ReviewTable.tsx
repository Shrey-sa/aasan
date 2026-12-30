"use client";

import type { OrganiserForReview } from "@aasan/contracts";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/Button";
import { Dialog } from "@/components/Dialog";
import { TextAreaField } from "@/components/Fields";
import { Table } from "@/components/Table";
import { ApiForm } from "@/features/forms/ApiForm";
import { ConfirmAction } from "@/features/forms/ConfirmAction";
import { read } from "@/lib/api";
import { useApi } from "@/lib/current-user";

import { rejectionSchema } from "./schemas";

export function ReviewTable({ applications }: { applications: OrganiserForReview[] }) {
  return (
    <Table
      caption="Applications"
      rows={applications}
      rowKey={(organiser) => organiser.id}
      columns={[
        { header: "Organiser", cell: (organiser) => organiser.name },
        { header: "Applicant", cell: ({ applicant }) => applicant.display_name },
        { header: "Email", cell: ({ applicant }) => applicant.email },
        {
          header: "Decision",
          cell: (organiser) => (
            <div className="flex gap-3">
              <Approve organiser={organiser} />
              <Reject organiser={organiser} />
            </div>
          ),
        },
      ]}
    />
  );
}

function Approve({ organiser: { id, name } }: { organiser: OrganiserForReview }) {
  const api = useApi();
  const path = { organiser_id: id };
  return (
    <ConfirmAction
      label="Approve"
      accessibleLabel={`Approve ${name}`}
      title={`Approve ${name}?`}
      confirmLabel="Approve"
      closeLabel="Go back"
      action={() =>
        read(api.POST("/api/v1/admin/organisers/{organiser_id}/approve", { params: { path } }))
      }
    >
      <p>
        They can then publish events for everybody to see. They are signed out now, and need a
        one-time code from their phone to sign in again.
      </p>
    </ConfirmAction>
  );
}

function Reject({ organiser: { id, name } }: { organiser: OrganiserForReview }) {
  const api = useApi();
  const router = useRouter();
  const [isOpen, setIsOpen] = useState(false);

  async function reject(rejection: { reason: string }) {
    await read(
      api.POST("/api/v1/admin/organisers/{organiser_id}/reject", {
        params: { path: { organiser_id: id } },
        body: rejection,
      }),
    );
    setIsOpen(false);
    router.refresh();
  }

  return (
    <>
      <Button variant="danger" aria-label={`Reject ${name}`} onClick={() => setIsOpen(true)}>
        Reject
      </Button>
      <Dialog open={isOpen} title={`Reject ${name}?`} onClose={() => setIsOpen(false)}>
        {isOpen && (
          <ApiForm
            form={`reject-${id}`}
            schema={rejectionSchema}
            initial={{ reason: "" }}
            submitLabel="Reject"
            submitVariant="danger"
            actions={
              <Button variant="secondary" onClick={() => setIsOpen(false)}>
                Go back
              </Button>
            }
            onSubmit={reject}
          >
            {(field) => (
              <TextAreaField
                label="Reason"
                hint="They will read this, and can apply again."
                rows={4}
                {...field("reason")}
              />
            )}
          </ApiForm>
        )}
      </Dialog>
    </>
  );
}
