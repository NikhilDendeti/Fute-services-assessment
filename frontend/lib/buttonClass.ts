export type ButtonVariant = "primary" | "secondary" | "danger" | "ghost" | "light";

/** Class string for button styling; usable from server and client components, and on <Link> (never nest a button in a link). */
export function buttonClass(variant: ButtonVariant = "primary", className = "") {
  const styles = {
    primary: "bg-ink text-white hover:bg-brand",
    secondary: "border border-ink text-ink hover:bg-ink hover:text-white",
    danger: "border border-fute text-fute hover:bg-fute hover:text-white",
    ghost: "text-ink hover:bg-sand/50",
    light: "bg-paper text-ink hover:bg-white",
  }[variant];
  return `inline-flex items-center justify-center gap-2 px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.14em] transition disabled:cursor-not-allowed disabled:opacity-40 ${styles} ${className}`;
}
