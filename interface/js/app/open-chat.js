// @ts-check
// Opens Reception's drawer on its Chat tab, the focus in the message field: the route names the agent and no tab, so the tab is asked of the drawer once
// the shell has drawn it (the shell draws in a microtask queued by `go`, before this one).

/** @param {import("./mount/index.js").MountContext} ctx @param {string} hash the route of Reception's drawer */
export function openChat(ctx, hash) {
  ctx.go(hash);
  Promise.resolve().then(() => { if (ctx.showTab) ctx.showTab("planning", "Chat", true); });
}
