# ASK.md

Fill this in before you write any B2 code.

List up to five questions you would ask the product owner about B2 (the access check and the
cost-tagging check). Next to each one, write the assumption you'll build on until you get an
answer.

| # | Question | Assumption I'll make |
|---|---|---|
| 1 | Can a `PropertyManager` ever be scoped to multiple `LandlordAccount`s or delegated to individual properties across accounts? | A `PropertyManager` is strictly scoped 1:1 to a single `LandlordAccount`, granting access to all properties/tenants/reports under that account and denying all others. |
| 2 | If a `ScreeningReport` references a missing `Tenant`, or a `Tenant` references a missing `Property` (stale/orphaned data), should access fail closed or emit an audit alert? | Fail closed and return `False` whenever any entity along `ScreeningReport -> Tenant -> Property -> LandlordAccount` cannot be resolved. |
| 3 | Should shared platform AWS resources (e.g., shared VPCs, org log buckets) be exempted from `landlord_account_id`, and do provider `default_tags` (`tags_all`) count as valid compliance? | No exemptions: check every `"create"` / `"update"` (including replace) resource that has a `"tags"` key in `change.after`, and read effective tags from `tags_all` when present (falling back to `tags`). |
| 4 | Must `landlord_account_id` match a known `LandlordAccount` ID / pattern (e.g., `la-*`), or only be present and non-blank? | Require `landlord_account_id` to be present and a non-blank string (`val.strip() != ""`) so the plan check remains self-contained and offline-deterministic. |
| 5 | How should Terraform values marked unknown until apply (`after_unknown` causing missing/null `landlord_account_id` in `change.after`) be treated? | Evaluate strictly against `change.after` (`tags_all` if present, else `tags`), flagging missing, `null`, or blank `landlord_account_id` values so untagged resources cannot pass CI. |
