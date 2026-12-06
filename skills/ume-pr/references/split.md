# Splitting a large change

Propose a split when the range is too large or mixed for one review. Leave every
branch, commit, and PR untouched until the user agrees to the proposed layers.

Propose independently verifiable layers, not mechanical file groupings: each
layer must carry a claim that can be shown true or false on that layer alone.
For each layer, record:

- **Claim**: what the layer says it does.
- **Proof**: the check that demonstrates the claim on the layer by itself.
- **Depends on**: the lower layers that must merge first.
- **Merge and deploy order**: the order to merge and any deployment stage a
  layer needs before the next one lands.
- **Migration compatibility**: follow [removing a shared interface](../../ume-conventions/references/reliability.md#removing-a-shared-interface)
  (expand, migrate callers, contract) and put destructive migrations (`UME-MIG001`)
  in front of a human for the rollout call.

Each layer becomes one PR whose base is the layer below it; the bottom layer
targets the real merge branch. Use the `gh-stack` skill when installed to link
the stack. A slice that cannot be verified on its own (a route stub without
its handler, a migration without the code that fills the column) is not a
layer.
