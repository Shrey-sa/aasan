const PREFIX = "aasan-draft:";

interface Draft {
  userId: string;
  /** Which form it belongs to, such as "new-event". */
  form: string;
}

const keyOf = ({ userId, form }: Draft) => `${PREFIX}${userId}:${form}`;

/** Remove the drafts in this tab, except those of one person. */
export function forgetDrafts({ exceptOf }: { exceptOf?: string } = {}): void {
  try {
    const all = Array.from({ length: sessionStorage.length }, (_, i) => sessionStorage.key(i));
    for (const key of all) {
      const isTheirs = exceptOf !== undefined && key?.startsWith(`${PREFIX}${exceptOf}:`);
      if (key?.startsWith(PREFIX) && !isTheirs) sessionStorage.removeItem(key);
    }
  } catch {
    // Some browsers block storage. Then nothing was kept either.
  }
}

/** Keep what somebody typed in this tab, while they sign in again. */
export function keepDraft(draft: Draft, values: Record<string, string>): boolean {
  try {
    sessionStorage.setItem(keyOf(draft), JSON.stringify(values));
    return true;
  } catch {
    return false;
  }
}

/** Give a draft back once. Drafts of anybody else who used this tab are removed. */
export function takeDraft(draft: Draft): Record<string, string> | null {
  forgetDrafts({ exceptOf: draft.userId });
  try {
    const kept = sessionStorage.getItem(keyOf(draft));
    sessionStorage.removeItem(keyOf(draft));
    return kept ? (JSON.parse(kept) as Record<string, string>) : null;
  } catch {
    return null;
  }
}
