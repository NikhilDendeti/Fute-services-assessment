// All timestamps come from the API in UTC. They are shown in the ORGANISATION's timezone (default Asia/Kolkata, "IST"),
// so everyone in an organisation sees the same clock regardless of where their device is set.

let displayTimezone: string | undefined;

/** Called once the signed-in organisation is known. Falsy resets to the device timezone. */
export function setDisplayTimezone(tz?: string | null) {
  displayTimezone = tz || undefined;
}

const KNOWN_LABELS: Record<string, string> = { "Asia/Kolkata": "IST", "Asia/Calcutta": "IST", UTC: "UTC" };

export function timezoneLabel(tz: string | undefined = displayTimezone): string {
  if (!tz) return "";
  if (KNOWN_LABELS[tz]) return KNOWN_LABELS[tz];
  try {
    const part = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "short" })
      .formatToParts(new Date())
      .find((p) => p.type === "timeZoneName");
    return part?.value ?? tz;
  } catch {
    return tz;
  }
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  try {
    const text = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short", timeZone: displayTimezone }).format(date);
    const label = timezoneLabel();
    return label ? `${text} ${label}` : text;
  } catch {
    return date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); // unknown timezone name
  }
}
