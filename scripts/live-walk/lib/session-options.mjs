// version: 0.1.0
// session-options.mjs — the one set of session options every live walk hands
// to the removal guard of scripts/docs-shots/lib/session.mjs, so no caller can
// leave out link resolution or widen the folders a run may delete. The guard
// itself stays single in docs-shots; this file only names the live-walk
// values, and docs-shots stays unaware of live walks.
//
// A run's temp root is realpath($TMPDIR)/tomo-live-walk-<runid>/ with the
// children vault/ (the run's vault copy), profile/, instance-root/ and home/.

/** Pass as `session` (or the `options` argument) to the session.mjs functions. */
export const LIVE_WALK_SESSION = Object.freeze({
	rootPrefix: "tomo-live-walk-",
	vaultName: "vault",
	removableChildren: Object.freeze(["vault", "profile", "instance-root", "home"]),
	resolveLinks: true,
});
