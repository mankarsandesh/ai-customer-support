import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";
import { useTheme } from "../lib/theme";

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

/* ---------- Button (button-primary, button-with-icon, button-icon) ---------- */

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-primary text-on-primary border-primary hover:opacity-90 shadow-card",
  secondary:
    "bg-surface-lowest text-on-surface border-outline-variant hover:bg-surface-low hover:border-outline shadow-card",
  ghost: "border-transparent text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
  danger: "border-transparent text-error hover:bg-error-container hover:text-on-error-container",
};

const SIZES: Record<Size, string> = {
  sm: "h-8 px-3 gap-1.5",
  md: "h-9 px-3.5 gap-2",
};

export function Button({
  variant = "secondary",
  size = "md",
  icon,
  className,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size; icon?: IconName }) {
  const iconOnly = icon && !children;
  return (
    <button
      {...props}
      className={cx(
        "inline-flex shrink-0 items-center justify-center rounded-lg border text-label-lg whitespace-nowrap",
        "transition-[background-color,border-color,color,opacity] duration-120 ease-out",
        "disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
        VARIANTS[variant],
        iconOnly ? (size === "sm" ? "size-8" : "size-9") : SIZES[size],
        className,
      )}
    >
      {icon && <Icon name={icon} className="size-4" />}
      {children}
    </button>
  );
}

/* ---------- Input field (input-field-text, input-field-icon) ---------- */

export const inputCls = cx(
  "w-full rounded-lg border border-outline-variant bg-surface-lowest px-3 py-2 text-body-md text-on-surface",
  "placeholder:text-on-surface-variant/70 transition-[border-color,box-shadow] duration-120 ease-out",
  "hover:border-outline focus:border-primary focus:outline-none focus:ring-3 focus:ring-primary-container",
);

export function SearchInput({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className={cx("relative", className)}>
      <Icon name="search" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-on-surface-variant" />
      <input type="search" {...props} className={cx(inputCls, "h-9 py-0 pl-9")} />
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-label-lg text-on-surface">{label}</span>
      {children}
      {hint && <span className="text-body-sm text-on-surface-variant">{hint}</span>}
    </label>
  );
}

/* ---------- Badges (badge-dot, badge-numeric) ---------- */

type Tone = "success" | "warning" | "error" | "info" | "neutral";

const TONE_CLS: Record<Tone, string> = {
  success: "bg-success-container text-on-success-container",
  warning: "bg-warning-container text-on-warning-container",
  error: "bg-error-container text-on-error-container",
  info: "bg-info-container text-on-info-container",
  neutral: "bg-secondary-container text-on-secondary-container",
};

const DOT_CLS: Record<Tone, string> = {
  success: "bg-success",
  warning: "bg-warning",
  error: "bg-error",
  info: "bg-info",
  neutral: "bg-outline",
};

const STATUS: Record<string, { tone: Tone; label: string }> = {
  open: { tone: "warning", label: "Open" },
  answered: { tone: "success", label: "Answered" },
  escalated: { tone: "error", label: "Escalated" },
  processing: { tone: "info", label: "Processing" },
  processed: { tone: "success", label: "Processed" },
  skipped: { tone: "neutral", label: "Skipped" },
  failed: { tone: "error", label: "Failed" },
  reply: { tone: "success", label: "Reply" },
  escalate: { tone: "error", label: "Escalate to human" },
};

export function StatusPill({ status, tone, children }: { status?: string; tone?: Tone; children?: ReactNode }) {
  const s = status ? STATUS[status] : undefined;
  const t = tone ?? s?.tone ?? "neutral";
  return (
    <span className={cx("inline-flex shrink-0 items-center gap-1.5 rounded-full px-2 py-0.5 text-label-sm", TONE_CLS[t])}>
      <span className={cx("size-1.5 rounded-full", DOT_CLS[t])} aria-hidden />
      {children ?? s?.label ?? status}
    </span>
  );
}

export function CountBadge({ children, active }: { children: ReactNode; active?: boolean }) {
  return (
    <span
      className={cx(
        "inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-label-sm tabular-nums",
        active ? "bg-primary text-on-primary" : "bg-surface-container text-on-surface-variant",
      )}
    >
      {children}
    </span>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded-md border border-outline-variant bg-surface-lowest px-1 font-mono text-mono-sm text-on-surface-variant shadow-card">
      {children}
    </kbd>
  );
}

/* ---------- Surfaces ---------- */

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cx("rounded-xl border border-outline-variant bg-surface-lowest shadow-card", className)}>
      {children}
    </div>
  );
}

/** Padded, width-limited page body for everything except the full-bleed inbox. */
export function Page({ children, narrow }: { children: ReactNode; narrow?: boolean }) {
  return (
    <div className={cx("mx-auto w-full animate-enter px-4 py-6 md:px-6 md:py-8", narrow ? "max-w-3xl" : "max-w-6xl")}>
      {children}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="text-headline-lg text-on-surface">{title}</h1>
        {description && <p className="mt-1 text-body-md text-on-surface-variant">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
    </header>
  );
}

const ALERT_ICON: Record<Tone, IconName> = {
  success: "check",
  warning: "alert",
  error: "alert",
  info: "info",
  neutral: "info",
};

export function Alert({ tone = "info", title, children }: { tone?: Tone; title?: string; children: ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : undefined} className={cx("flex gap-3 rounded-xl px-4 py-3", TONE_CLS[tone])}>
      <Icon name={ALERT_ICON[tone]} className="mt-0.5 size-4" />
      <div className="min-w-0 text-body-sm">
        {title && <p className="text-label-lg">{title}</p>}
        <div className={cx(title && "mt-0.5")}>{children}</div>
      </div>
    </div>
  );
}

export const ErrorText = ({ children }: { children: ReactNode }) => <Alert tone="error">{children}</Alert>;

export function Empty({ icon, title, children }: { icon?: IconName; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
      {icon && (
        <span className="mb-3 grid size-10 place-items-center rounded-full bg-surface-low text-on-surface-variant">
          <Icon name={icon} />
        </span>
      )}
      <p className="text-title-md text-on-surface">{title}</p>
      {children && <p className="mt-1 max-w-sm text-body-sm text-on-surface-variant">{children}</p>}
    </div>
  );
}

export function Avatar({ name, brand }: { name: string; brand?: boolean }) {
  return (
    <span
      aria-hidden
      className={cx(
        "grid size-8 shrink-0 place-items-center rounded-full text-label-lg",
        brand ? "bg-kale text-matcha" : "bg-surface-container text-on-surface",
      )}
    >
      {name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

export function ThemeToggle({ className }: { className?: string }) {
  const { dark, toggle } = useTheme();
  return (
    <Button
      variant="ghost"
      size="sm"
      icon={dark ? "sun" : "moon"}
      onClick={toggle}
      aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
      title={dark ? "Light mode" : "Dark mode"}
      className={className}
    />
  );
}

/* ---------- Icons (1.5px stroke, 20px grid) ---------- */

const PATHS = {
  inbox: "M3 11.5 5.2 4.6A1.5 1.5 0 0 1 6.6 3.5h6.8a1.5 1.5 0 0 1 1.4 1.1L17 11.5M3 11.5V15a1.5 1.5 0 0 0 1.5 1.5h11A1.5 1.5 0 0 0 17 15v-3.5M3 11.5h4l1 2h4l1-2h4",
  pulse: "M2.5 10h3.5l2-5 4 10 2-5h3.5",
  book: "M4 15.5V4.5A1.5 1.5 0 0 1 5.5 3H16v11H5.5A1.5 1.5 0 0 0 4 15.5Zm0 0A1.5 1.5 0 0 0 5.5 17H16M7.5 6.5h5",
  send: "M17 3 8.5 11.5M17 3l-5 14-3.5-5.5L3 8l14-5Z",
  sliders: "M4 5.5h7m3 0h2M4 14.5h2m3 0h7M11 3.5v4M6 12.5v4",
  logout: "M8 17H5.5A1.5 1.5 0 0 1 4 15.5v-11A1.5 1.5 0 0 1 5.5 3H8m5 10.5L16.5 10 13 6.5M16.5 10H8",
  refresh: "M16 10a6 6 0 1 1-1.8-4.3M16 3.5v3h-3",
  plus: "M10 4.5v11M4.5 10h11",
  x: "M5.5 5.5l9 9m0-9-9 9",
  menu: "M3.5 6h13M3.5 10h13M3.5 14h13",
  search: "M15 9A6 6 0 1 1 3 9a6 6 0 0 1 12 0ZM13.3 13.3 17 17",
  sun: "M10 13.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM10 2.5V4m0 12v1.5M2.5 10H4m12 0h1.5M4.7 4.7l1 1m8.6 8.6 1 1m-10.6 0 1-1m8.6-8.6 1-1",
  moon: "M16.5 12.2A6.5 6.5 0 0 1 7.8 3.5a6.5 6.5 0 1 0 8.7 8.7Z",
  back: "M12 4.5 6.5 10l5.5 5.5",
  draft: "M13.5 3.5l3 3L7 16H4v-3l9.5-9.5Z",
  alert: "M10 7.5v3.5m0 2.5v.01M8.7 3.3 2.4 14.5a1.5 1.5 0 0 0 1.3 2.2h12.6a1.5 1.5 0 0 0 1.3-2.2L11.3 3.3a1.5 1.5 0 0 0-2.6 0Z",
  info: "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm0-7.5V14m0-7.5v.01",
  check: "M4.5 10.5l3.5 3.5 7.5-8",
  mail: "M3 5.5h14v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-9Zm0 0 7 5.5 7-5.5",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, className }: { name: IconName; className?: string }) {
  return (
    <svg
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      className={cx("size-4.5 shrink-0", className)}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
