import type { ReactNode } from "react";
import type { Company } from "../lib/types";
import { Avatar, Button, ThemeToggle } from "./ui";

/** Full-page frame for first-login screens (password, onboarding). */
export function SetupShell({ company, onLogout, children }: {
  company: Company; onLogout: () => void; children: ReactNode;
}) {
  return (
    <div className="min-h-dvh bg-surface">
      <header className="flex h-16 items-center justify-between border-b border-outline-variant px-4 md:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <Avatar name={company.name} brand />
          <div className="min-w-0">
            <p className="truncate text-title-md">{company.name}</p>
            <p className="text-label-sm text-on-surface-variant">Support desk</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <ThemeToggle />
          <Button variant="ghost" size="sm" icon="logout" onClick={onLogout}>Log out</Button>
        </div>
      </header>
      <main className="mx-auto w-full max-w-2xl animate-enter px-4 py-8 md:py-12">{children}</main>
    </div>
  );
}
