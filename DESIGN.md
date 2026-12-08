# Lock the skill directory, not the repository

**Recommendation:** give each independently reviewed skill one entry in a versioned JSON lock. Keep fetching separate from placement: Nix reads the lock into `agents.defaults.skills.entries`, which also accepts a local directory or a derivation. Updating the lock never writes into an agent's home directory. A Git revert restores both the selected bytes and their placement.

## The operator's contract

Run in the directory that owns `skills.lock.json` (or pass `--lock FILE` before the command). The flake exports `.#agent-skills`:

```sh
agent-skills add backnotprop/bro --skill bro       # defaults to skills/bro
agent-skills add maximilianpw/agent-skills --skill swarm \
  --path opencode-skills/swarm --harness opencode
agent-skills list
agent-skills diff bro                             # no lock write
agent-skills update bro --rev <reviewed-commit>   # or omit --rev for HEAD
agent-skills remove swarm
```

`add` accepts `--rev` too. A missing/moved directory fails; the tool never substitutes another skill with the same name. The default upstream is the repository's default branch. The version-1 lock combines intent and resolution so a routine add changes **one file**:

```json
{
  "version": 1,
  "skills": {
    "bro": {
      "repo": "backnotprop/bro",
      "path": "skills/bro",
      "rev": "08f40b4ba959d11ce7dcddd13aa2a6ab720be3a5",
      "hash": "sha256-9rFA8U0t1PyteDNU5Z/Fkxf8W6yrztTZVFF5Hqjmvec="
    }
  }
}
```

```nix
agents.defaults.skills.entries = inputs.agent-tools.lib.readSkillLock {
  inherit pkgs;
  lockFile = ./skills.lock.json;
};
```

The key is the installed directory name. Use the upstream frontmatter name; the prototype doesn't rewrite or lint YAML. `path` is an explicit directory (no wildcards, absolute paths or `..`). The CLI verifies a readable `SKILL.md`, and checks that symlinks resolve inside the fetched subtree. GitHub public repository subdirectories are the supported remote source; repository-root skills, Git LFS, submodules, tracked tags/branches, private credentials and interactive discovery are outside this prototype. Local sources can be declared directly, e.g. `agents.defaults.skills.entries.catch-up.source = ./vendor/catch-up;`.

`rev` identifies upstream history; `hash` authenticates the **recursive Nix output**, including scripts, executable bits, links and references. Neither a Git commit nor a hash of just the Markdown is the right content-change signal. `diff` compares the old and candidate subtrees; it prints both revisions, a unified `SKILL.md` diff and a file-change summary (also for supporting-file-only changes). `update` shows the same review and replaces only the named entry. Unchanged subtree hash means no write even if upstream HEAD advanced. Use the candidate SHA from `diff` for a review-stable update. Output is sorted, timestamp-free JSON; a parent-directory lock and compare-before-rename reject racing CLI writes. Git remains the review and rollback interface.

## Fetch and install

`nix-prefetch-git` at authoring time and `pkgs.fetchgit` at build time use the same anchored non-cone sparse directory, `rootDir`, and no submodules. `rootDir` re-roots the result; consumers need neither directory discovery nor import-from-derivation for these entries. The pinned [fetcher](https://github.com/NixOS/nixpkgs/blob/3c1b4aef12b6d7161428c0a4caf721a9ebc69277/pkgs/build-support/fetchgit/default.nix) and [prefetch implementation](https://github.com/NixOS/nixpkgs/blob/3c1b4aef12b6d7161428c0a4caf721a9ebc69277/pkgs/build-support/fetchgit/nix-prefetch-git#L122-L130) set Git's partial clone filter to `blob:none` before checkout. A server must honor filtering for transfer savings. Two skills can mean two Git negotiations. The two real Psychopomp outputs contained four files totaling 31,526 bytes at `a32d347`; that is file payload, not measured network traffic. Ancestor licenses are outside the subtree: retain required notices explicitly.

Unrestricted entries follow the enabled harnesses' ordinary skills directories, including legacy include/exclude filters. Harnesses sharing a directory see its **union**; the [existing resolver](https://github.com/maximilianpw/agent-tools/blob/14f41438a4fda56bc7523a3ec7e7f7ef74e4eddb/modules/agents.nix#L139-L152) rejects conflicting paths at the same destination, not different sets. Filtering alone is not isolation. For `harnesses = ["opencode"]`, place the link only at `<opencode configDir>/skills/<id>` (or `.opencode/skills/<id>` for projects); [OpenCode discovers it natively](https://opencode.ai/docs/skills#discovery). Disabled OpenCode gets no link. Other target subsets fail until there is a tested private discovery route. In particular `.claude/skills` isn't Claude-private: OpenCode reads it too. “Only” describes managed discovery locations with standard harness configuration, not access control. Reject collisions between explicit and discovered IDs rather than silently shadowing an adapted copy.

## Vendoring and adaptations

Keep three different things explicit: **what gets installed**, **which upstream bytes were reviewed**, and **what the local author changed**.

* **Straight Git pin:** install the fetched output. Updates need no merge.
* **Small local adaptation:** transform the locked derivation with a reviewed patch in the consumer. `diff` compares upstream with upstream, never local prose with remote HEAD. Rebuild the transformed skill after updating; a context mismatch must fail the build and require a human rebase. For Psychopomp the consumer applies a zero-fuzz trigger-description patch and restores the license/attribution. Explainer Motion is byte-identical upstream at this pin and needs only the notices. The migration builds both and compares the entire outputs with the existing adapted directories.
* **Substantial rewrite / website:** install a version-controlled directory (locally or as a locked subtree of the vendor repo). The existing [Git provenance](https://github.com/maximilianpw/agent-skills/blob/829f3457db2710b4220d9e96ae445ab5eb9cee9a/upstream-skills.json) tracks paths, licenses, and the reviewed commit separately from local prose. The [site provenance](https://github.com/maximilianpw/agent-skills/blob/829f3457db2710b4220d9e96ae445ab5eb9cee9a/upstream-sites.json) tracks the extracted skill's SHA-256, not the changing HTML shell; entries can even address one reference inside a skill. No network scraper belongs in Nix evaluation or activation. Keep running `npm run check:upstreams` in the vendor repo; updating its installed revision is a separate, reviewable operation. Proposed next step: expose these checks through an explicit read-only provider for `diff`; record a reviewed upstream snapshot for textual site diffs, and advance its baseline only after the vendor accepts the adaptation. The prototype does not automate that acceptance or merge edits.

## Research and alternatives

The [Agent Skills spec](https://agentskills.io/specification) defines a directory with `SKILL.md`, required `name` and `description`, and optional supporting files. Its `compatibility` field is descriptive; it defines neither an installer, a targeting map nor a lock. Fetching just `SKILL.md` breaks relative links and scripts.

Vercel's CLI provides the useful UX precedent. At [`fc1cc73`](https://github.com/vercel-labs/skills/tree/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b), the [project lock](https://github.com/vercel-labs/skills/blob/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b/src/lock/local.ts) is timestamp-free `skills-lock.json` v2, keyed by installed name; entries carry source/provider, optional `ref`, `commit`, `skillPath` (the Markdown path), and an installed-folder hash. The [global lock](https://github.com/vercel-labs/skills/blob/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b/src/lock/global.ts) is v3 at `$XDG_STATE_HOME/skills/.skill-lock.json` or `~/.agents/.skill-lock.json`; it can record a GitHub tree SHA and timestamps. Its [update command](https://github.com/vercel-labs/skills/blob/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b/src/commands/update/update.ts) filters by skill/source. Its [GitHub download path](https://github.com/vercel-labs/skills/blob/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b/src/sources/blob.ts) uses tree/blob data and hosted snapshots; [Git fallback](https://github.com/vercel-labs/skills/blob/fc1cc73bceaeba2ffa1d1d8f8a0096663f504c6b/src/sources/git.ts) is not a sparse subtree guarantee. Borrow its lock granularity; leave installation to Nix.

| Design | What it buys | Why choose or decline |
|---|---|---|
| Keep repository pins + selection lists | Least migration; one revision for an entire suite. [npins](https://github.com/andir/npins#usage) already supports updating named pins; all-at-once is wrapper policy. [niv](https://github.com/nmattia/niv#how-do-i-import-a-subpath-of-a-source) appends a directory after fetch. [`flake = false`](https://nix.dev/manual/nix/latest/command-ref/new-cli/nix3-flake.html#flake-inputs) and [`fetchTree`](https://nix.dev/manual/nix/latest/language/builtins.html#builtins-fetchTree) also provide source-tree locks. | Good for a coherent small suite. Selecting a subpath after fetching (or a flake `dir`) is not a sparse network fetch. Pin review and selection remain separate. |
| Adopt a source registry or generated catalog | [Kyure-A/agent-skills-nix](https://github.com/Kyure-A/agent-skills-nix/blob/6286dc27cb0dc3eb8eb3eea50d750efd54bdfc07/docs/source-registry.md) reconciles manifests with an npins-backed lock and supplies target selection. [sudosubin/agents.nix](https://github.com/sudosubin/agents.nix/blob/6f2ba70d13315c9da9cf02be78cd5d3b2e9187b4/README.md) exposes catalog packages. [nvfetcher](https://github.com/berberman/nvfetcher/blob/master/app/Config/PackageFetcher.hs) supports `git.sparseCheckout` and generates Nix/JSON. | Credible if catalog breadth or release tracking dominates. A registry indexed by repository still needs per-skill review and adaptation policy; nvfetcher adds generated artifacts but no harness placement. |
| **Per-skill lock + existing agent-tools links** | One CLI edit, independent review, fixed-output sparse subtree, ordinary Nix for transforms. | Recommended for mixed provenance and independently updated skills. Costs one entry/fetch per selected skill and a small CLI to maintain. Keep legacy sources for suites better managed together. |

The [Home Manager Claude module](https://github.com/nix-community/home-manager/blob/8eb1f6c4d3ab977a0d154dd4f057cdebefaacc1e/modules/programs/claude-code/options.nix#L444-L467) already accepts complete skill directories, and also models plugins/marketplaces. Its [OpenCode module](https://github.com/nix-community/home-manager/blob/8eb1f6c4d3ab977a0d154dd4f057cdebefaacc1e/modules/programs/opencode.nix#L467-L496) uses a native skill directory. These solve placement, not source updates. For project-only distribution, [flake-skills](https://github.com/papercomputeco/flake-skills/blob/18d23769c53d859ad59ec50e10e215ec16856f06/README.md) composes skill flakes and synchronizes them at shell entry.

## Incremental migration

1. Add each skill at its **current** reviewed commit. Preserve the existing installed ID and filters. Remove it from the old source/include list (or exclude it from bulk discovery); remove a repository pin only after its last consumer is gone.
2. Move private entries and remove their hand-written harness config in the same commit. Inspect evaluated Home Manager destinations, including absence from shared and compatibility directories.
3. Keep `mine`, unconverted npins and their existing updater. Leave `agent-skills` packaging intact for Pi and other consumers. Check patches and notices before switching any source of truth. For future updates use the lock-owning directory, e.g. `cd modules/agent-tools && agent-skills diff bro`.
4. Before wider rollout, decide whether to support release refs and catalog-assisted path discovery, and which harnesses have genuinely private routes. Keep website extraction with the publishing repository unless a second consumer needs the same adapter.
