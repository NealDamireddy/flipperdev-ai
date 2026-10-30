# B086 model-oracle preflight

- Dashboard sequence: Temp low 20→25, switch focus, high 70→65; Right/Left page navigation preserves Temp [25,65] and high focus while Pressure remains [30,80] and low focus. Repeated increases clamp high at 100 and preserve low+5.
- Polygon: inserting between (10,20) and (50,20) produces (30,20) at index 1; repeated insertion/deletion respects counts 8 and 3; coordinates are clamped to [0,100].
- Virtual list: insertion after selected ID 20 preserves selection 20; deleting it selects successor 41. Six insertions after ID 10 preserve its selection, fill capacity with expected IDs, and six Downs move to index 6 with first visible index 2. Capacity insertion and deletion of the sole row are no-ops.
- Schema and pinned source hashes checked before handoff. No GUI simulation/device claim.
