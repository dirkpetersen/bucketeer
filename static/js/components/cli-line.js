import { h } from "../dom.js";
import { icon } from "../icons.js";
import { copyText } from "../clipboard.js";
import { toast } from "./toast.js";

// A ready-to-copy command in the smallest type, with a copy button. The text is set with
// `text` (never markup), so a bucket name can't inject anything.
export function cliLine(cmd, label) {
  const copy = h("button", { class: "cli-copy", type: "button", title: "Copy the command", "aria-label": label },
    icon("copy", "icon"));
  copy.addEventListener("click", async () => {
    const ok = await copyText(cmd);
    toast[ok ? "show" : "error"](ok ? "Command copied." : "Could not copy. Select the command and copy it by hand.");
  });
  return h("div", { class: "cli-line" }, h("code", { text: cmd }), copy);
}
