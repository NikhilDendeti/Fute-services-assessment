// All landing-page copy and demo data lives here. Data is synthetic (the assessment's sample briefs).

export const REPO_URL = "https://github.com/NikhilDendeti/Fute-services-assessment";

export const PROBLEMS = [
  { title: "The brochure still says limestone.", body: "The facade changed in the brief. Marketing printed the old one." },
  { title: "Sales is quoting last week’s date.", body: "The gallery opening moved. Nobody told the team taking calls." },
  { title: "No one knows which version is approved.", body: "Three files, four chats, and a decision that lives in someone’s head." },
];

export const STEPS = [
  { n: "01", title: "Upload", body: "Design uploads the revised brief as a new version. Earlier versions are kept, never overwritten.", detail: "v2 · alpha_project_a_v2.txt" },
  { n: "02", title: "Compare", body: "AI lists every change with a quote from both versions. Anything uncertain is labelled.", detail: "3 changes found" },
  { n: "03", title: "Review", body: "An authorised reviewer approves or rejects each change, with a comment.", detail: "Approve · Reject" },
  { n: "04", title: "Align", body: "Approved changes become current. The affected teams are alerted.", detail: "Marketing · Sales alerted" },
];

export type DemoField = { key: string; label: string; v1: string; v2: string };
export const DEMO_FIELDS: DemoField[] = [
  { key: "facade", label: "Entrance facade", v1: "limestone", v2: "terracotta" },
  { key: "clubhouse", label: "Clubhouse area", v1: "1,200 sqm", v2: "1,350 sqm" },
  { key: "gallery", label: "Sales gallery opening", v1: "15 March 2027", v2: "22 March 2027" },
  { key: "mix", label: "Apartment mix", v1: "2 and 3 BHK", v2: "2 and 3 BHK" },
];

export type DemoChange = { id: string; fieldKey: string; departments: { name: string; action: string }[] };
export const DEMO_CHANGES: DemoChange[] = [
  {
    id: "facade",
    fieldKey: "facade",
    departments: [
      { name: "Design", action: "Update elevations and material boards." },
      { name: "Marketing", action: "Replace facade renders in the brochure." },
    ],
  },
  {
    id: "clubhouse",
    fieldKey: "clubhouse",
    departments: [
      { name: "Sales", action: "Update the amenity sheet." },
      { name: "Marketing", action: "Correct the clubhouse area in all copy." },
    ],
  },
  {
    id: "gallery",
    fieldKey: "gallery",
    departments: [
      { name: "Sales", action: "Tell the team the new opening date." },
      { name: "Marketing", action: "Reschedule launch invitations." },
    ],
  },
];

export const TRUST = [
  { title: "Every change shows its evidence", body: "Each change quotes both versions of the brief, and we check the quotes really are in the text." },
  { title: "Invented changes are dropped", body: "If the AI reports a change the documents don’t support, it never reaches a reviewer." },
  { title: "Uncertainty is labelled", body: "Anything inferred or unverified carries a clear “check before approving” warning." },
  { title: "Nothing is current until approved", body: "Only a reviewer can approve. The rule is enforced on the server, not just in the interface." },
  { title: "Every decision is recorded", body: "Who decided, what they decided and why, kept as a permanent history." },
];

export const ROLES = [
  { role: "Design", sees: "Uploads each revised brief, runs the comparison, and watches changes move through review." },
  { role: "Reviewer", sees: "A focused queue of changes with evidence, department impact, and one-click decisions." },
  { role: "Marketing", sees: "An alert the moment an approved change affects brochures, renders or launch copy." },
  { role: "Sales", sees: "The current approved facts, and a clear note of what changed and when." },
];

export const TENANT_POINTS = [
  { title: "Separate by design", body: "Each organisation’s projects, briefs and people are isolated at every query. Another organisation’s data looks like it doesn’t exist." },
  { title: "Permissions on the server", body: "Roles are made of permissions. Hidden buttons are a convenience; the server is the gate." },
  { title: "Onboard without new code", body: "A new organisation is a configuration file and one command: name, branding, approval rules, people." },
  { title: "Keys stay server-side", body: "The AI key lives in server environment variables. Usage is logged and capped per organisation." },
];

export const FAQ = [
  { q: "What files can I upload?", a: "Plain text (.txt) and text-based PDF files. Scanned, image-only or encrypted PDFs are refused with a clear message." },
  { q: "What if the AI gets it wrong?", a: "Its output is checked against the briefs. Changes the documents contradict are dropped, quotes it can’t find are flagged, and a person approves every change before it becomes current." },
  { q: "Who can approve a change?", a: "Only users whose role includes the review permission. Organisations can also require a comment on every decision, or stop reviewers approving their own comparisons." },
  { q: "Can another organisation see our projects?", a: "No. Every query is scoped to your organisation, and requests for another organisation’s items return “not found”." },
  { q: "What does it cost to run?", a: "Each AI call logs its tokens, there is a daily comparison limit per organisation, and identical comparisons are served from cache." },
  { q: "How do we add another organisation?", a: "Add a configuration file describing the organisation, its teams and its people, then run the onboarding command. No code change or redeploy." },
];
