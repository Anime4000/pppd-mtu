# AGENTS.md

# PPPD-MTU Development Policy

## Project Identity

Project: pppd-mtu

Purpose: Maintain reusable Linux PPP daemon patches for MTU negotiation and PPP payload handling.

This repository contains original modifications developed independently of the upstream PPP daemon.

## 1. Copyright and Attribution

- Preserve all existing copyright notices and author attribution.
- Never remove or overwrite original patch author information.
- Never claim existing implementations as newly authored work.
- Preserve third-party copyright and license notices.
- Do not fabricate contributors or Git authorship.
- Do not relicense upstream components without authorization.

## 2. Patch Preservation

Files under `patches/` are first-class project source files.

AI agents MUST:

1. Preserve existing patch files unless explicitly instructed otherwise.
2. Never silently delete, replace, rename or rewrite an existing patch.
3. Never discard original implementation logic during patch regeneration.
4. Preserve patch descriptions, author information and commit metadata.
5. Explain the reason for every modification to an existing patch.
6. Keep patch numbering and application order consistent with `patches/series`.
7. Preserve compatibility with the documented upstream PPPD versions.

When modifying an existing patch, review its original implementation and explain the changes before applying them.

## 3. Patch Integrity

Before committing changes:

- Verify that all patches apply to their documented upstream versions.
- Check patch ordering.
- Check for missing or duplicate modifications.
- Verify that patch metadata remains intact.
- Run available tests and build checks.

Never report a patch as tested if it has only been generated or inspected.

## 4. AI-Assisted Development

AI agents may assist with:

- C implementation
- Debugging
- Patch generation
- Regression testing
- Documentation
- Compatibility improvements

AI agents must not:

- Remove attribution to conceal the original author.
- Replace original patches with unrelated implementations without authorization.
- Introduce undocumented upstream code.
- Modify project licensing or copyright ownership.
- Present existing project contributions as independent AI-generated work.

## 5. Contribution Requirements

Substantial changes must include:

- A clear description of the modification.
- The reason for the modification.
- Affected PPPD versions.
- Testing results.
- Appropriate contributor attribution.

Use Git commits to preserve development history.

## 6. Licensing

The repository license and third-party licensing requirements must be respected.

Do not assume that all upstream PPPD components and patches share identical licensing conditions.

Preserve applicable license notices and document the provenance of incorporated code.

## 7. Important Rule

The original implementation, patch history, attribution and project identity must remain traceable.

When uncertain whether a change would overwrite original work, STOP and request clarification rather than silently replacing it.
