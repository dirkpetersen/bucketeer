import { toast } from "./components/toast.js";

// True when this person must save a default budget number before creating a bucket
// (administrators may create without one). The server's gate is the same rule.
export const needsDefaultBudget = (opts) => !!opts.budgetRequired && !opts.defaultBudgetNumber;

// Instead of opening a create dialog that the server would refuse: say why and go to the
// profile (app.js listens for the event, marks budgetMissing and opens #/profile).
export function askForDefaultBudget() {
  toast.show("Save a default budget number in your profile first. It is filled in for every new bucket.", { timeout: 8000 });
  window.dispatchEvent(new CustomEvent("bucketeer:budget-missing"));
}

// Instant feedback for a budget number; the server (budget.py) is authoritative and
// may also apply an administrator-defined format. Returns "" when fine.
export const BUDGET_MAX_LEN = 64;
const ALLOWED = /^[A-Za-z0-9 +\-=._:/@]+$/;

export function checkBudget(raw) {
  const v = raw.trim();
  if (!v) return "";
  if (v.length > BUDGET_MAX_LEN) return `At most ${BUDGET_MAX_LEN} characters.`;
  if (/[\p{Cc}\p{Cf}]/u.test(v)) return "Control characters are not allowed.";
  if (!ALLOWED.test(v)) return "Use only letters (A-Z), digits, spaces and the characters + - = . _ : / @";
  return "";
}
