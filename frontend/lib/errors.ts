const COMPARISON_ERRORS: Record<string, string> = {
  ai_timeout: "The AI took too long to answer. Your briefs are safe — try again.",
  ai_provider_error: "The AI service is unavailable right now. Your briefs are safe — try again shortly.",
  ai_invalid_output: "The AI returned something we could not trust, so nothing was saved. Try again.",
};

/** Plain-language explanation of a failed comparison. */
export function friendlyComparisonError(code: string, fallback = "The comparison did not complete."): string {
  return COMPARISON_ERRORS[code] ?? fallback;
}
