**News and weather update · 16 December 2026** · [Combined owner setup](NEWS_WEATHER_SETUP.md) supersedes earlier instructions on hosted news analysis, manual free checks and weather mapping. The [Gemini guide](GEMINI_LIVE.md) explains eligibility. A key and a successful probe are required. No gain in match prediction accuracy has been established.

# Sports news intelligence

**The local worker can suggest what to check. Only a separately reviewed claim can become a study input.** The initial evaluation found meaningful errors on publisher text. No hosted model ran, no remote API key was needed, and no gain in cricket prediction accuracy has been demonstrated.

## From source to study

1. Configure [authorized RSS](ACTIVATION_SOURCES.md) or [GNews](ACTIVATION_GNEWS.md) for the correct live innings. Confirm that the agreement covers local headline analysis, retention and intended use. The news worker reads stored headlines. It does not fetch articles, send text to AI services, follow instructions inside articles or initiate purchases. Source retrieval keeps its own frequency and quota.
2. Each new eligible capture stores a digest of the policy and of the original evidence row. Current approval, exact policy, headline and fixture terms must still match at processing. A rotated GNews key invalidates the old approval. Older unbound headlines remain in their original review store and cannot be silently reclassified as traceable observations. The worker considers up to 32 fresh live innings and the newest 100 bound headlines per innings per sweep. Offline mode stops this sweep.
3. The local classifier requires both full team names. A ground report also needs the actual venue. A clearly stated possessive can suggest a player and side. Otherwise the side or player stays unknown. Newsroom region comes from the reviewed RSS profile. A GNews article uses its original publisher host, with region left unspecified. This supports configured regional and international desks. It cannot guarantee geographic coverage.
4. The owner checks the original source, subject, match and source family. Enter a separate short authorized summary, original publication time with UTC offset and public HTTPS permalink. Include the exact venue in a verified ground report. Mark the review and evaluation permission only after verification. An owner-reviewed report remains one person's assessment. The same report imported from a bulletin or repeated by a syndicator cannot be an independent confirmation.
5. The as-of snapshot checks publication, receipt, processing and expiry against the forecast cutoff. Times appear in UTC, including ISO timestamps. A newly reviewed item starts at that review's receipt time and can never affect a past cutoff. The owner can record a correction with the newer publication time. Same-family corrections supersede earlier claims. Conflicting reviewed claims for one subject, role and side withdraw that signal. Conflicting headline suggestions are shown separately and have no vote.
6. A study feature requires two agreeing reviewed sources with different declared publisher families, sufficiently distinct summaries and distinct host suffixes. Opinions also require independent named speakers. The conservative last-two-label host check can discard unrelated publishers under a shared public suffix such as `.co.uk`. A human must still check common ownership, wire attribution, quoted sources and aliases. Exact identity and content hashes detect mismatches. They do not authenticate a publisher.

### Reading the evidence

Confidence labels describe support. **Low** is a review suggestion or unverified claim. **Medium** can mean agreement between two local classifiers, a single checked summary or a corroborated opinion. **High** is reserved for corroborated reviewed factual assertions. None is a calibrated probability. The script-based language labels for English, Hindi, Urdu, Bengali and Tamil can confuse other languages using the same scripts. Simple literal rules cover only some non-English phrases. Review the original text before acting.

| Topic | Examples of distinctions | Maximum age from publication |
|---|---|---:|
| Player form | Strong or weak recent form | 72 hours |
| Injury and fitness | Reported injury, fitness doubt, return to fitness | 168 hours |
| Availability | Available, unavailable or doubtful for the match | 48 hours |
| Confirmed XI | Named in, omitted from or confirmed lineup | 12 hours |
| Team announcements | Squad, captain and replacement decisions | 48 hours |
| Pitch | Dry, slow, bounce, seam, spin, damp and other surface reports | 24 hours |
| Weather | Rain, clear skies, dew, humidity, wind, cloud or heat | 1 hour |
| Strategy | Attack or defend | 24 hours |
| Batting order | Promoted or moved down | 12 hours |
| Retired player or expert opinion | Batting, bowling or neutral | 48 hours |
| Commentator opinion | Batting, bowling or neutral | 24 hours |

A news headline is capped at 48 hours and at the authorization deadline when earlier. An injury tag alone does not establish absence from the XI. A dew report is distinct from the timed [ground observation protocol](CONDITIONS_INPUT.md). No text generates a dew probability.

## Prospective inputs

[news_intel.py](news_intel.py) produces separate sparse factual and opinion dictionaries, immutable report references, conflicts and a version digest. There are 43 possible factual indicators and nine opinion indicators. A present indicator is 1. Omitted indicators mean **unknown**. Team selection news, doubtful status and some pitch labels remain visible without an indicator. No sign, coefficient or impact on the odds is assumed.

The joint study consumes these inputs only through the prospective validation and [news trial](news_trial.py) interfaces. A nonzero existing news adjustment, an invalid ledger row or an overfull snapshot suppresses candidate signals. The older single-feature learner excludes new categories and requires reviewed evidence plus the independent-clock eligibility filter. The research worker never fits a model, writes an offset or changes a published forecast. Test extraction and future forecast quality separately. For the latter, compare contemporaneous control, facts, opinions and combined models on the same eligible attempts and disjoint future match dates.

## Measured local comparison

[Reproducible measurements](news_measurements.json) include input and source hashes. [Seventy synthetic cases](news_holdout.json) were separate from training phrases and the older public test set. The cases were authored for this implementation and include representative language, synonyms, ambiguous claims, negations and unrelated sports. They are a development check with shared vocabulary, not an independently collected prevalence sample. No fitted parameter was estimated on these cases.

For like-for-like comparison, the common six topics are injury, team, pitch, weather, expert and other. Form, availability, XI, strategy and batting order map to team. Retired players and commentators map to expert. Macro F1 averages the six topic F1 scores equally. The kind metric separates reports, opinions and unclear material. Abstentions remain in the denominator.

| Method | Common topic correct | Macro F1 | Kind correct | Non-facts called reports | Median / p95 per headline |
|---|---:|---:|---:|---:|---:|
| Existing keywords | 20/70 | 0.4026 | 47/70 | 23/25 | 0.073 / 0.142 ms |
| Weighted character n-grams | 30/70 | 0.4706 | 47/70 | 5/25 | 0.231 / 0.510 ms |
| Typed local extractor | 64/70 | 0.9363 | 61/70 | 0/25 | 0.356 / 0.798 ms |

The typed method got 62/70 detailed categories correct and **61/70 complete category, claim and kind triples**. Misses included implied changes to the XI and batting order, and unconventional descriptions of speakers. The other two methods do not predict typed claims. Timing uses five warm passes on this machine, excluding retrieval, storage and UI. Each local option incurred zero hosted API usage. Hardware and electricity were not measured.

**The public-text result changes the interpretation.** On the separate [18 previously sourced examples](contextual_cases.json), the character model got 14/18 common topics and 14/18 kinds right. The typed extractor scored 12/18 topics and only 6/18 kinds, with four abstentions. Keywords achieved 12/18 topics and 15/18 kinds but called all three non-facts reports. The typed extractor's narrow patterns miss natural language. The application uses it for review suggestions alongside the character model. No result establishes a universally better classifier or a betting advantage.

## Hosted alternatives checked 15 December 2026 UTC

These are published standard text rates in USD per million uncached input and output tokens. The last column assumes 10,000 requests, each with 1,000 billable input tokens and 100 billable output tokens. Actual prompts, schema overhead, reasoning tokens, retries, country, taxes, service tier and account terms may change the invoice. **No remote accuracy, latency, reliability or spend was measured.**

| Model | Input | Output | Illustrative total |
|---|---:|---:|---:|
| OpenAI [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna) · [pricing](https://developers.openai.com/api/docs/pricing) | $0.10 | $0.50 | $1.50 |
| Google [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) · [pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-3.1-flash-lite) | $0.25 | $1.50 | $4.00 |
| Anthropic [claude-haiku-5-5](https://platform.claude.com/docs/en/about-claude/models/overview) · [pricing](https://platform.claude.com/docs/en/about-claude/pricing) | $0.10 | $0.50 | $1.50 |

- OpenAI [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) constrain the output format. Validate refusals, incomplete responses and factual consistency separately. [API data controls](https://developers.openai.com/api/docs/guides/your-data) describe default exclusion from training unless opted in, abuse log retention typically up to 30 days and endpoint-specific state. Turning off response storage alone does not remove all logs.
- Google [structured output](https://ai.google.dev/gemini-api/docs/structured-output) accepts schema-constrained JSON. Check [paid and unpaid service terms](https://ai.google.dev/gemini-api/terms) carefully. Paid API prompts and replies are excluded from product improvement under those terms, with limited safety logging. Unpaid service terms can permit product improvement. Avoid submitting confidential data.
- Anthropic [structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) are suitable for testing short extractions. The quoted tier assumes prompts within 100,000 tokens. Commercial API inputs and outputs are [excluded from training by default](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training). [Retention](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data) is normally up to 30 days, with exceptions including safety, contractual and legal requirements.

A schema validates shape. It cannot identify the correct fixture, verify news, measure cricket outcomes or prove the independence of two sources. No supplier benchmark used here measured this exact task.

## Repeatable evaluation with no network transport

From the application folder run the bundled interpreter. These commands never read API keys or submit prompts.

```powershell
.\runtime\python.exe -B news_eval.py
.\runtime\python.exe -B news_eval.py --packet openai
.\runtime\python.exe -B news_eval.py --packet gemini
.\runtime\python.exe -B news_eval.py --packet claude
.\runtime\python.exe -B news_eval.py --score approved_answers.json
```

The optional packet contains only synthetic texts in a deterministic shuffled order, opaque IDs, the prompt, response schema, model identifier and packet digest. It contains no gold labels, private fixture data or owner reports. A separately authorized evaluator can submit one item at a time with the packet prompt and schema. Use the same limits and retry policy for each candidate. Record the exact provider version, UTC date, first-attempt failures, refusals, billed input and output, latency and actual charges separately. Do not retry until the score looks better.

For scoring, supply a UTF-8 JSON object with `provider`, `model`, `packet_sha256` copied from the packet and `results` keyed by opaque item ID. Each item has an `answer` with exactly `category`, `claim` and `kind`, plus integer `input_tokens` and `output_tokens` alongside the answer. Use a null answer for a billed refusal. Omitted or invalid answers count as abstentions and never reduce the denominator. The importer cannot authenticate who ran the model or audit an invoice. Its findings are for research only. The [offline tests](test_news_intel.py) cover blinding, refusal accounting, source changes, stale clocks, identity, conflicts, duplicate reports, source permissions and separation from live forecasts.
