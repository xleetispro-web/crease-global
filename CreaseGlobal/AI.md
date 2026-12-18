# Evaluating cricket news labels

**15 December 2026 · Offline development study.** Two local methods ran. No external model ran, no prompt left the machine and no API or account was activated. A suggestion can help a reviewer label an item. It cannot verify a report, determine a player’s fitness, identify a match or authorize a forecast change.

## Results

[Reproduce the run](contextual.py) with the commands below in the application directory. The [saved results](contextual_results.json) include SHA-256 digests, paired counts, topic F1, language breakdowns and individual disagreements. The commands read public examples and print results. They do not read the private news store.

```powershell
.\runtime\python.exe -B contextual.py
.\runtime\python.exe -B -m unittest test_contextual -v
```

| Measure on 18 examples | Keyword baseline | Local text similarity |
|---|---:|---:|
| Primary topic correct | 12 | 14 |
| Mean F1 over six topics | 0.6500 | 0.8206 |
| Report, opinion or unclear correct | 15 | 14 |
| Broad cricket relevance correct | 12 | 15 |
| Language code correct | 18 | 18 |
| All four correct | 12 | 13 |
| Unknown topic | 0 | 2 |
| Opinion classified as a report, out of three | 3 | 0 |

The models agreed on ten correct topics and both missed two. The similarity model alone got four right and the keywords alone got two right. The illustrative two-sided exact paired McNemar test gives p = 0.6875. These examples cannot establish superiority. A constant report label and a constant cricket label each score 15 of 18 on their respective fields. The similarity method misclassified a calf problem as weather and a tennis result as commentary. Keep all outputs under human review.

The keyword baseline uses the first category from sports_news.triage. For comparison only, the broad Cricket fallback maps to Other, Expert to opinion, other topics to report, and script to likely language. Those added defaults do not measure a native fact detector. The local alternative compares character sequences of length 3–5 against [60 separate authored phrases](contextual_train.json) using inverse document frequency weights and cosine similarity. It abstains at low similarity or narrow margins. Simple modal and negation rules estimate claim type. Script can confuse Urdu with Arabic and Hindi with Marathi, or classify other Latin-script languages as English. This small five-language study cannot measure those errors.

## Cases and evidence

The [18 labelled cases](contextual_cases.json) are original, short paraphrases of separate public reports, three per topic. Some were translated for this study. Each case has a source and a single reviewer label. The training and test strings are disjoint. Repeated publishers, selected topics and similar phrasing limit independence. These are retrospective cases, with no independent annotation panel or preregistered test set. No private fixtures or customer reports were used.

| Topic | Evidence in case order |
|---|---|
| Injury | [E01](https://www.icc-cricket.com/tournaments/champions-trophy-2025/news/injury-rules-india-pace-ace-out-of-icc-men-s-champions-trophy-2025) · [E02](https://www.cricket.com.au/news/4211900) · [E03](https://www.cricket.com.au/news/4386390/alyssa-healy-australia-odi-captain-world-cup-england-calf-injury-wicketkeeper-hundreds-semi-finals) |
| Team selection | [E04](https://www.bcci.tv/news/article/india-s-squad-senior-men-s-for-england-test-series-announced) · [E05](https://www.pcb.com.pk/press-release-detail/pakistan-name-odi-and-t20i-squads-for-new-zealand-tour.html) · [E06](https://www.ecb.co.uk/news/4285192) |
| Playing surface | [E07](https://www.icc-cricket.com/media-releases/melbourne-pitch-rated-as-unsatisfactory) · [E08](https://www.icc-cricket.com/media-releases/mirpur-pitch-rated-as-unsatisfactory) · [E09](https://www.icc-cricket.com/news/indore-pitch-rating-for-india-australia-encounter-changed-after-bcci-appeal) |
| Weather interruptions | [E10](https://www.icc-cricket.com/tournaments/champions-trophy-2025/news/live-group-b-giants-australia-and-south-africa-set-for-tussle-in-rawalpindi) · [E11](https://www.icc-cricket.com/tournaments/t20cricketworldcup/news/live-rain-delays-toss-in-florida-as-sri-lanka-and-nepal-chase-first-victory) · [E12](https://www.cricket.com.au/news/3317188/australia-look-to-repeat-uae-heroics-after-mcg-washout) |
| Attributed opinion | [E13](https://www.icc-cricket.com/tournaments/champions-trophy-2025/news/ponting-dismisses-world-cup-ghosts-ahead-of-india-australia-champions-trophy-semi-final) · [E14](https://www.icc-cricket.com/tournaments/mens-t20-world-cup-2026/news/shastri-picks-favourites-for-the-t20-world-cup-2026) · [E15](https://www.icc-cricket.com/tournaments/womens-t20-worldcup-2026/news/hussain-predicts-semi-finalists-at-women-s-t20-world-cup-2026) |
| Other sports | [E16](https://worldathletics.org/download/competition?filename=AT-PV-M-f----.RS6.pdf&path=%5Cpdf%5C7190593%5C&updatedOn=09%2F15%2F2025+13%3A50%3A59&urlslug=pole-vault-Official+Results#page=1) · [E17](https://www.fifa.com/es/articles/argentina-le-gano-por-penales-a-francia-y-se-consagro-campeon-del-mundo) · [E18](https://ausopen.com/history/honour-roll/mens-singles) |

## Optional connectors

`contextual.suggest(text)` runs entirely locally. It returns category, kind, language and relevance. Report means a claim about an event or decision. Expert views and predictions remain opinions even when the speaker is accurately quoted. Cricket relevance applies to the sport generally. A reviewer must independently check source, language, match identity, polarity, timing and attribution through the [news workflow](NEWS.md).

The optional `contextual.review(provider, text, approval, transport)` processes one exact snippet. No transport, credentials, SDK, upload command or background model worker is supplied. The reviewed owner integration supplies a synchronous callback receiving a fixed URL, headers and UTF-8 JSON body, returning raw JSON bytes from a successful POST. Authentication lives only in that trusted transport. This permits mock testing without an account. The current connectors are **schema-tested offline and unverified against live endpoints**.

| Provider key and model | Contract and missing requirements | Standard USD per million text tokens, input / output |
|---|---|---:|
| openai · gpt-6-luna | [Responses](https://developers.openai.com/api/docs/quickstart) with [strict structured text](https://developers.openai.com/api/docs/guides/structured-outputs) and store disabled. Requires authorized Bearer token and model access. | [$0.10 / $0.50](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| gemini · gemini-3.1-flash-lite | [generateContent](https://aistudio.google.com/api-reference/generate-content/generate-content) with JSON output schema and an authorized x-goog-api-key. Verify regional availability and data handling. | [$0.25 / $1.50](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite) |
| claude · claude-haiku-5-5 | [Messages](https://platform.claude.com/docs/en/api/messages/create) using [output_config.format](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), x-api-key and version header. | [$0.10 / $0.50 for prompts up to 100k](https://platform.claude.com/docs/en/models/haiku-5-5/overview) |
| ollama · qwen3:4b | [Local chat](https://docs.ollama.com/api/chat), [JSON schema](https://docs.ollama.com/capabilities/structured-outputs) and an already installed, approved [model](https://ollama.com/library/qwen3:4b). Restrict to loopback with cloud features disabled. | Local compute only, unmeasured |

For 1,000 reports with 2,000 input and 400 billed output tokens each, the published text rates imply about $0.40, $1.10 and $0.40 respectively, before tax, retries and ancillary charges. Each connector allows up to 512 generated tokens. Actual billing depends on usage and provider rules. These illustrations grant no authority to incur a charge.

### Approval boundary

Before a manual experiment, obtain a lawful source and explicit processing rights for the selected processor. Review the exact text, remove identifiers, URLs, sensitive personal data, names and private match details, then obtain approval for its SHA-256 digest. Automated filtering is incomplete. Do not pass raw private evidence or source articles. Require approved data handling, no training or retention outside agreed terms, no incremental charge and provider-side spending protections. If these conditions cannot be verified, leave the callback disconnected.

The required approval dictionary contains exactly these fields.

- provider and model must match the table. sha256 is the lowercase digest of the exact UTF-8 text, available with contextual.digest. rights_ref identifies a local authorization record.
- expires is a timezone-aware ISO timestamp within the next 24 hours. owner_approved, deidentified, no_incremental_charge and processing_permitted must each be true. These are local attestations, independently checked by the operator. The caller controls one-use authorization, quota and audit logging.
- CREASE_OFFLINE=1 blocks review callbacks. Enforce pinned destination, TLS for remote requests, no redirects or proxies, short deadlines, response limits, no retries or credentials in logs and no tool execution. Never send any benchmark or private content without separate permission. No callback belongs in a public web route.

Requests use a fixed untrusted-data prompt and enumeration schema. The local guard rejects common embedded instructions, markup and sensitive-looking tokens. Responses require the expected model family, successful completion, a single answer, a valid schema and consistent labels. Unknown fields in the label object, tool actions, refusals and partial output are rejected. No text from a model is rendered or executed. Neither the text filter nor the schema proves a classification correct.

## Prospective comparison protocol

1. Assemble a newly authorized test set. Split by time and reporting family, hold out whole events and deduplicate translations, syndicated copies and paraphrases. Include denials, conflicting reports, rain forecasts, tactical opinions, unrelated sports, mixed languages, unsafe instructions and unknown cases.
2. Have two language-qualified reviewers label each snippet independently, blind to predictions. Record disagreements and adjudication. Freeze examples, source times, model revisions, prompts, schema, pricing assumptions and evaluation rules before testing.
3. Compare on identical eligible snippets with balanced request order. Never send IDs, links, labels or outcomes as model input. Keep provider‐specific budget, request count, output tokens, wall time and rejection status. Save only permitted hashes and enum labels. Count refusals, malformed results and timeouts as abstentions. Use `contextual.score(rows, predictions)` with a dictionary keyed by case ID.
4. Report topic macro F1, abstentions, false factual labels, language and relevance errors, exact rows, latency percentiles and cost per accepted item. Quantify uncertainty by resampling whole matches or source clusters. Keep development and final tests separate. A news label gain alone cannot justify changing cricket probabilities. That requires separate prospective outcome testing under the live ledger rules.
