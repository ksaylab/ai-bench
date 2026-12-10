# Battery changelog

Every change to a battery, with the reason, so the pruning (METHODOLOGY.md 8.3) is public. Each change makes a new
battery version (`battery` in `meta.json`): runs of different versions are never merged or compared.

The hash stays the identity of a battery version. Since 2026-11-18 each one also has a name (v1, v2, v3...) in
[`versions.csv`](versions.csv), shown next to the hash in `scores.csv` and `calibration/anchors.csv`
(`battery_version`) and under every `verdicts.md` table. A battery without a name fails the tests: name it when it
changes. "draft" marks a version that ran once on the anchors and was fixed the same day.

## 2026-12-10

- Battery `docs` **v1** (`c193701ffe94`), run on the anchors (`calibration/runs/2026-12-10-2000-openrouter-docs-v1`,
  3 repeats, `--max-tokens 16384` for all three because the Qwen3-VL endpoint caps the output there, US$0.046):
  `z-ai/glm-5.3-flash` 63/63, `qwen/qwen3-vl-235b-a22b-instruct` 57/63 (one of them an HTTP 429 from the provider,
  kept as recorded: 91.9% without it; the GLM sets the ceiling), floor `mistralai/ministral-3b-2512` 46/63.
- Its screening (US$0.045) found 12 of the 21 cases `too_easy` (14 on the v1 run itself, `calibration/pruning.md`),
  six of the seven hard ones among them, and one
  `ceilings_disagree` (`bc2_latest_values`, kept: Qwen3-VL takes the 14/03 column for the newest visit). The floor
  failed on the number format, not on the reading. The battery was kept whole by the maintainer's decision, an
  exception to METHODOLOGY.md 8.3 written there: reading clean fictitious documents is solved, and what separates
  local models is the private set of real documents and speed.
- Spend on the anchors for `docs`, all screenings and both v1 runs included: about US$0.21 (cap US$0.50).

- Battery `docs` rebuilt as **extraction only** (design addendum of 2026-12-10), `v1 draft 6` (`c193701ffe94`): of
  the 20 cases of `v1 draft 5`, 13 asked for a sum, a difference, a conversion or a count and 2 for a comparison with
  the reference range, so the battery measured arithmetic, which the text batteries already measure; and several
  cases shared a document and its trap (4 on the thermal receipt, 3 on the two-visit body composition). Now 21
  cases, 7 per tier, each on its own document, each asking to copy 3 or 4 values; the difficulty comes from the
  image. Kept as they were (already extraction only): `bc_four_values` and `blood_count` (now easy) and
  `receipt_photo_cable` (now medium). Seven existing documents get a new extraction case; 11 new documents
  (`body-composition-3` segmental, `blood-panel-3` full blood count, `prescription-4`, `receipt-4`,
  `prescription-5-stamp-photo`, `body-composition-4-printout-photo`, `blood-panel-4-lowres`,
  `meal-plan-3-handwritten`, `body-composition-5-handwritten-form`, `receipt-5-perspective`,
  `prescription-6-cursive-photo`). Removed: `bc2_changes`, `bc2_fat_mass_drop`, `bc2_latest_weight`,
  `blood_out_of_range`, `lab2_out_of_range`, `lab2_platelet_drop`, `meal1_fruit_lunch`, `meal2_chicken_week`,
  `meal2_dinner_fish`, `meal_plan_gap`, `receipt2_accessories`, `receipt3_cash`, `receipt3_cheese`,
  `receipt3_count`, `receipt3_top_item`, `rx3_prednisolone`, `rx3_prednisolone_course`. The anchor run of
  `v1 draft 5` was stopped at 14 of 180 calls. A case the anchors and the floor all pass gets a harder image, not a
  harder question.
- Battery `docs` v1 draft (`7213cdca7309`) screened on the anchors (`calibrate --smoke`, 3 repeats each, US$0.037;
  smoke runs are not published): `qwen/qwen3-vl-235b-a22b-instruct` 51/54, `z-ai/glm-5.3-flash` 54/54 (on
  `inceptron/fp8`, see METHODOLOGY.md 8.2), the floor `mistralai/ministral-3b-2512` 40/54. 13 of the 18 cases were
  `too_easy` (both ceilings and the floor passed every repeat), 4 of them tagged hard: they asked to copy a number
  printed clearly. The 4 cases that separated the floor all hide a reading trap (a thousands separator read as a
  decimal point, kcal read as thousands, a unit price against a line total, a sum of clock times), and so do the
  failures of the local models on real documents (a year, a discount, debit against credit, a count).
- `blood_out_of_range` (`ceilings_disagree`: GLM 3/3, Qwen3-VL 0/3) reviewed and kept: the expected list matches the
  printed ranges; Qwen3-VL also lists HDL 48 ("superior a 40") and triglycerides 131 ("inferior a 150").
- The 13 `too_easy` cases were removed and 13 harder ones written, each with a reading trap, on five new documents
  (`scripts/make_docs_images.py`): `body-composition-2` (two visits, the newest on the left, the columns named only
  by date), `blood-panel-2-photo` (the previous result next to the current one, counts in x10³/µL),
  `prescription-3-handwritten` (1½ tablets, a daily maximum in tablets of 1 g), `receipt-3-photo` (a faded thermal
  receipt with no item count, item discounts, PIX and cash with change) and `meal-plan-2` (a week as a 7-column
  table). `prescription-1`, `prescription-2-handwritten` and `receipt-1` are no longer used and were deleted; the
  five images still in use are byte for byte the same. Tiers: 6 easy, 6 medium, 6 hard. New version `v1 draft 2`
  (`e343f5a3313f`), to be screened on the anchors before v1.
- Second screening (`v1 draft 2`, US$0.039): 7 cases kept, 5 `ceilings_disagree` and 6 `too_easy`. The 5 where the
  ceilings disagree (GLM 3/3, Qwen3-VL 0/3) were reviewed and kept: the prompts are unambiguous and Qwen3-VL misreads
  them (it takes the right-hand column of `body-composition-2`, 14/03, for the newest visit, flips the sign of a drop
  the prompt asks to be negative, counts 12 units instead of 15 and 4 fish dinners instead of 3). The 6 `too_easy`
  cases were rewritten again on the same documents (`v1 draft 3`, `c30c7fdc1ee4`).
- Third screening (the 6 rewritten cases only, `--cases`, US$0.012): 2 kept, 1 `ceilings_disagree` (`lab2_platelet_drop`:
  Qwen3-VL drops the x1000 the prompt asks for) kept, 3 still `too_easy` and removed (`lab2_hdl`, `rx3_date_count`,
  `meal2_free_day`): 15 cases that separate.
- 10 new candidates on the existing images (`v1 draft 4`, `fddc9424b625`), screened with `--cases` (US$0.018): 7
  separated, 3 `too_easy` removed (`receipt2_installment`, `meal1_water_snack`, `receipt3_bread`). Of the 7, two more
  cases on the column order of `body-composition-2` (`bc2_bmr_latest`, `bc2_fat_mass_old`) were left out: with them a
  model that misreads that one table would lose 5 cases of 22; one case per tier keeps that trap
  (`bc2_latest_weight`, `bc2_changes`, `bc2_fat_mass_drop`).
- Battery `docs` v1 draft 5 (`c49ecf43a6c2`): 20 cases, 3 easy, 9 medium and 8 hard. Fewer easy cases than a third: an easy
  case the floor passes on every repeat is `too_easy`, so the easy ones that stay are those with a small reading
  trap (cash and change on a faded receipt, an item discount, the newest of two dated columns).

## 2026-11-19

- Batteries v4 of `agent`, `chat_pt` and `rag`: v3 plus 7 cases that a small model that reasons fails. v3 was
  screened on the floor, which answers without reasoning; the reference anchor `ibm-granite/granite-4.2-8b` (full
  thinking mode, METHODOLOGY.md 8.2) passed v3 at 78.4% in `agent`, 93.0% in `chat_pt` and 94.4% in `rag`
  (`calibration/runs/2026-11-18-1731-openrouter-granite-reference`, US$0.05). No v3 case was removed, so v3 and v4
  scores stay close and comparable.
- 21 candidates screened on the reference anchor and `z-ai/glm-5.3-flash` (3 repeats each, `calibrate --smoke --cases`,
  US$0.058; smoke runs are not published). A candidate got in only when the reference anchor failed at least one
  repeat and the GLM passed every repeat:
  - `agent` (3): `refund_half_late_over_50` (half the total, two conditions), `close_after_business_days` (business
    days, with a ticket resolved on a Saturday) and `refund_budget_skip` (skip the order that would pass the cap). The
    reference anchor acted on one order of the two in every repeat.
  - `chat_pt` (3): `deadline_tiradentes` (3 business days across a national holiday), `lisbon_time_summer` (Lisbon
    in summer time to São Paulo) and `weekday_new_year_2027`. In the last one the reference anchor named the right day
    in English ("Friday") in every repeat: it fails on answering in Portuguese, not on the date.
  - `rag` (1): `vacation_accrued_may` (full months worked and the 3-month wait, [3]).
  - Left out as ambiguous: `installments_extra_pct` (the reference anchor answered "10" without "%") and
    `contractor_vpn_expiry` (2026-07-04 or 2026-07-05 depending on whether the first day of access counts).
  - Left out because the reference anchor passed every repeat, or a ceiling failed: `agent`
    `meeting_three_business_days`, `refund_converted_capped`, `refund_cancelled_order`; `chat_pt` `count_letter_r`,
    `fewest_coins`, `five_letters_no_a`, `reverse_long_word`; `rag` `meal_trip_across_change`, `room_last_booking_day`,
    `lost_laptop_two_deadlines`, `payments_deputy_lead`, `carryover_plus_accrual`.
- Batteries now: `coding` 20 (v2), `rag` 19, `agent` 20, `chat_pt` 22 cases (v4).

## 2026-11-14 (after the anchor run)

- The anchor run of v3 (`calibration/runs/2026-11-14-1953-openrouter-anchors`, US$0.33) left `agent` within the
  target and `chat_pt` with 13 useful cases (3 easy ones still passed by the floor). Two more changes, each with a
  new anchor run of its battery only:
  - `agent` `two_matching_orders`: both ceilings looked up the two orders with `get_order` before answering
    (`deepseek/deepseek-v4-pro` in every repeat), a fair read-only step that the case failed as an action. The
    history now has those two lookups, so asking which order is the only right next step. On the new run
    (`...-2022-openrouter-anchors`, US$0.11) each ceiling fails it once, by refunding one of the orders unasked.
  - `chat_pt`: a third screening round (6 candidates, US$0.001). In: `business_days_deadline` (5 business days
    from a Friday), `compound_interest` and `flight_duration` (a flight across midnight); the floor passed none
    of the 3 repeats of the first two and 1 of `flight_duration`. Out: `split_bill_service` and
    `weekday_after_100_days` (the floor passed every repeat) and `words_ending_dade` (the floor wrote right words
    and failed only on numbering and bold, the same skill as `words_ending_cao`).
- Batteries now: `coding` 20, `rag` 18, `agent` 17, `chat_pt` 19 cases.

## 2026-11-14

- Batteries v3 of `agent`, `chat_pt` and `rag`, after the v2 pruning report. `coding` did not change.
- Fixed the pruning report: its summary counted the cases of every calibrated battery version, so a battery with two
  versions looked twice its size. It now counts only the current version (`pruning(..., current=...)`).
- Too easy (every repeat of the floor passed them). Each battery keeps 2 easy cases, meant to be passed by small
  models (METHODOLOGY.md 8.3); the others left:
  - `agent`: `no_tool_needed` and `priority_schema` left; `weather_call` and `contact_schema` stay.
  - `chat_pt`: `email_summary` and `translate_keep_code` left; `explain_vpn` and `formal_rewrite` stay.
  - `rag`: `password_length` and `vacation_one_day_short` left; `answer_absent` and `single_passage` stay.
- New cases, screened on the floor and `z-ai/glm-5.3-flash` before the anchor run (3 repeats each,
  `calibrate --smoke --cases`, US$0.008 in all; smoke runs are not published). A candidate got in only when the floor
  failed it and the GLM passed it:
  - `agent` (4 of 17): `two_matching_orders` (two orders match the request: ask which), `meeting_missing_time`
    (no start time given: ask), `refund_cheapest_order` (pick the cheapest of four results) and
    `meeting_first_monday` (the first Monday of next month).
  - `chat_pt` (3 of 8): `date_plus_45_days`, `raise_then_discount` (a raise and then a discount on the new value) and
    `words_ending_cao`.
  - Left out because the floor passed every repeat: `agent` `weather_home_unit`, `currency_european_format`,
    `meeting_month_rollover`, `ticket_by_title`, `refund_shipping_only`, `split_after_conversion`,
    `weather_two_cities`, `convert_before_comparing`, `refund_cap_then_ticket`, `retry_currency_code`,
    `skip_done_step`, `two_matching_tickets`; `chat_pt` `letter_count`, `notice_without_word`, `pronoun_reference`,
    `false_premise_world_cup`, `false_premise_pluto`.
  - Left out as ambiguous: `agent` `outage_priority`. The GLM added tags of its own (`outage`, `checkout`) to the
    one asked for, and nothing in the request forbids that.
- `rag` `vpn_effective_date`: `cite_only` removed, reversing the review of 2026-11-04. The access starts on the next
  business day, and [7] says the offices are closed on weekends: a fair source for why 2026-03-14 and 2026-03-15 are
  not business days, not an unrelated passage. `deepseek/deepseek-v4-pro` failed every repeat for citing it. [1]
  is still required.
- Batteries then: `coding` 20, `rag` 18, `agent` 17, `chat_pt` 16 cases.

## 2026-11-04

- After the anchor run of the grown batteries (`calibration/runs/2026-11-04-0754-openrouter-anchors`, 720 calls,
  US$2.00), its answers were reviewed and the batteries fixed where the checker or the tagging was wrong. No prompt,
  history or tool changed, so the saved answers were rescored (`python3 -m aibench rescore`) instead of rerun: the
  rescored run (`...-rescored-20261104-1315`) is the baseline (v2). Only 3 verdicts changed, all of
  `z-ai/glm-5.3-flash` (235/240 to 238/240); the floor passed nothing new.
  - Checker version 3: an initial or a title (`D. Pedro`, `Dr. Silva`) does not end a sentence.
    `false_premise_holiday` failed the same model twice at "4 sentences" for three, cut at `D. Pedro I`. Known
    limit: a sentence that really ends in a one-letter capital (`plan B.`) is joined to the next one.
  - `rag` `sev3_no_target`: the forbidden `within (15|60) minutes` also caught a correct comparison ("severity 1
    incidents must be acknowledged within 15 minutes ... this does not apply to severity 3"). It now forbids only an
    answer that starts with a time or gives severity 3 one.
  - Tiers from the data: the floor passed every repeat of `chat_pt` `translate_keep_code` and `incident_summary`
    (medium), `rag` `answer_absent` (medium) and `vacation_one_day_short` (hard), now easy. Every case the pruning
    calls too easy is now in the easy tier, which is meant to be passed by small models (8.3).
  - Reviewed and kept: `rag` `vpn_effective_date` (`ceilings_disagree`). `deepseek/deepseek-v4-pro` gets the date
    right but also cites [7], the office hours passage, for "closed on weekends", and fails every repeat on
    `cite_only`; `z-ai/glm-5.3-flash` cites only [1]. Citing a passage that is not about the VPN policy counts as a
    failure; the floor fails on the date itself.
  - Also seen, no change: `coding` `parse_brl` was cut at 32768 tokens once out of 3 for `deepseek/deepseek-v4-pro`
    (it passed the other two); `chat_pt` `incident_summary` failed `z-ai/glm-5.3-flash` twice over 60 words, with a
    title (titles count as words).
- Checker version 2 (`cases.CHECKER_VERSION`), a new version of every battery: the checker version is now part of
  the battery version, so runs checked by different rules are never merged (before, only the case files were, and
  the rag checker change of 2026-11-03 kept the version).
  - `words`: a number with `:`, `/`, `.` or `,` inside (`14:02`, `100/100`, `1.234,56`) is one word, as a reader
    counts it. `incident_summary` failed `z-ai/glm-5.3-flash` at 61 words, 57 counted that way.
  - `sentences`: a markdown heading line (`# What is a VPN?`) is a title, not a sentence; it still counts as
    words. `explain_vpn` failed the same model at "4 sentences" for three sentences under a heading.
  - Found by screening every case on `z-ai/glm-5.3-flash` at effort `high` (1 repeat): of its 6 failures, these 2
    were the checker; the other 4 (`compact_number_br`, `parse_brl`, `sort_names_br`, `list_without_words`) were the
    model's own mistakes, and at effort `max` it passed all 6. No other verdict of the examples or of those answers
    changed.

## 2026-11-03

- `coding`: `parse_log_line` now says that the level may be in any case in the line. The prompt said "level is
  uppercase without brackets", which describes the output but reads as the input; the tests send `[warning]` and
  `[error]`. In the first run of this battery version, `deepseek/deepseek-v4-pro` matched the level with `[A-Z]+`
  and failed for that reason only (it weighed lowercase input in its reasoning and ruled it out from the prompt).
  That run was stopped after 7 calls and is not kept.
- `agent`: from 7 to 15 cases (4 easy, 2 medium, 9 hard), after the first anchor run found all 7 too easy (the
  floor passed every one on every repeat).
  - Two new checker features (`aibench/cases.py`): kind `tool_calls` (several calls in one answer, in any order)
    and `history` (earlier calls and their results sent before the answer, so a case checks the agent's next step).
  - Five new tools in `agent_tools.json`, close to the old ones on purpose: `get_order`, `update_ticket`,
    `refund_order`, `schedule_meeting`, `list_tickets`; `search_orders` now says what a customer id looks like.
  - Removed as too easy: `ticket_call`, `currency_call`, `orders_call`. Kept as easy cases: `weather_call`,
    `no_tool_needed`, and the two JSON output cases `contact_schema` and `priority_schema` (moved from medium to
    easy), so structured output is still tested.
  - Added 11 cases where the floor fails because it has to reason over the data, not because of the tool or its
    arguments: relative dates (`meeting_relative_date`, `meeting_next_week_tuesday`), picking, filtering or adding
    up a tool result (`ticket_for_oldest_order`, `refund_late_orders`, `close_old_resolved`, `refund_some_items`,
    `priority_from_sum`), acting on a result (`act_on_result_threshold`), stopping at a limit
    (`refund_above_total`), looking up before acting (`look_up_before_refund`) and asking for a missing id
    (`ask_for_customer_id`).
  - Screened before entering (METHODOLOGY.md 8.3), in three rounds: of 33 candidates, the floor passed 22 on
    every repeat, which were left out (it chooses tools and builds arguments well); `z-ai/glm-5.3-flash` passed
    the other 11 on every repeat. `ask_for_customer_id` first failed both anchors, because `search_orders` did not
    say that a customer id is not a name; the tool now says it.
  - Tiers are the author's tagging, to be checked against the next anchor run.
- `chat_pt`: from 6 to 15 cases (3 easy, 8 medium, 4 hard), after the first anchor run found 4 of the 6 too easy.
  - Removed as too easy: `false_premise_pt` (three new false premises replace it) and `meeting_owners`. Kept:
    `incident_summary` and `formal_rewrite` (they already separated models), and `explain_vpn` and
    `email_summary` as easy cases (`email_summary` moves from medium to easy: the floor passes it).
  - Added 11 cases of everyday Portuguese: false premises (`false_premise_states`, `false_premise_holiday`,
    `false_premise_capital`), grammar (`grammar_fix`), dates (`dates_in_order`, `relative_deadlines_order`,
    `weekday_of_date`) and following the instruction exactly (`yes_no_only`, `exact_word_count`,
    `list_without_words`, `translate_keep_code`).
  - Screened before entering (METHODOLOGY.md 8.3), in two rounds: of 22 candidates, the floor passed 11 on every
    repeat, which were left out; `z-ai/glm-5.3-flash` passed the other 11, `list_without_words` only at effort
    `max` (at `high` it left its draft and its self-correction in the answer). The floor still passes
    `list_without_words` and `translate_keep_code` 2 of 3 times.
  - During the screening four patterns were fixed because they failed right answers: `reassigned_task_owners`
    ("Treinar" for "treinamento") and `no_jargon_explanation` (it required repeating the 40 minutes), both then
    left out because the floor passed them; `weekday_of_date` (the GLM named another year's weekday while
    explaining); and the Portuguese check on one-line answers (`exact_word_count`, `weekday_of_date`), where the
    pattern already requires Portuguese words.
  - Tiers are the author's tagging, to be checked against the next anchor run.
- `rag`: from 8 to 20 cases (2 easy, 8 medium, 10 hard), after the first anchor run found 6 of the 8 too easy.
  - Removed as too easy: `newer_rule_wins`, `similar_entity`, `two_facts`, `long_needle`. Kept: `long_two_hops` (it
    already separated models), `answer_absent`, and two easy cases, `single_passage` and `password_length`.
  - New fixed document `ops` in `rag_documents.json` (16 passages of internal policies: rules with exceptions,
    dates when a rule takes effect, limits that change, a chain of teams).
  - Added 16 cases where the answer has to be worked out from the passages, not copied: dates and deadlines
    (`credential_rotation_date`, `vpn_effective_date`, `sev2_after_midnight`, `vacation_one_day_short`), rules that
    changed (`meal_limit_by_date`, `meal_domestic_unchanged`, `purchase_quotes_after_change`, `purchase_cfo`,
    `purchase_exact_threshold`), joining passages (`payments_oncall_lead`, `long_renamed_room`,
    `long_three_hops`, `long_updates_out_of_order`), an explicit "no target" that is not "not in the document"
    (`sev3_no_target`), a half-answerable question (`partly_absent`) and a false premise
    (`false_premise_office_hours`).
  - Screened before entering (METHODOLOGY.md 8.3), in two rounds: of 24 candidates, the floor passed 8 on every
    repeat, which were left out; `z-ai/glm-5.3-flash` passed the other 16 on every repeat. The floor still passes
    some of them sometimes: `partly_absent` and `vacation_one_day_short` 2 of 3, `meal_limit_by_date` and
    `long_updates_out_of_order` 1 of 3.
  - During the screening `sev3_no_target` stopped accepting "not in the document" (wrong: the document says there
    is no target), and `long_renamed_room` only forbids 4402 as the Boreal room's code (the GLM named it as the
    other room's code and was failed).
  - Tiers are the author's tagging, to be checked against the next anchor run.
- `coding`: from 6 to 20 cases (2 easy, 12 medium, 6 hard), after the first anchor run found 5 of the 6 too easy
  (the floor passed them on every repeat).
  - Removed as too easy: `fizzbuzz`, `merge_intervals`, `top_k_frequent`. Kept: `parse_duration` (it already
    separated models) and two easy cases, `is_palindrome` and `word_count`, so the `easy` tier still exists.
  - Added 17 cases of everyday code, with the traps written into the prompt and covered by the tests: parsing
    (`split_csv_line`, `parse_headers`, `parse_log_line`), money and numbers (`compact_number_br`,
    `allocate_cents`, `reached_threshold`, `parse_brl`), dates (`add_business_days`), ordering by a spec
    (`semver_compare`, `build_order`, `natural_sort`), text (`sort_names_br`, `wrap_text`), config and data
    (`set_ini_value`, `deep_merge`, `latest_by_key`) and networks (`ip_allowed`).
  - Screened before entering (METHODOLOGY.md 8.3): of 20 candidates, the floor passed `free_slots`,
    `last_business_day` and `slugify` on every repeat, so they were left out. It failed the other 17 on every
    repeat (`allocate_cents` on 2 of 3), and `z-ai/glm-5.3-flash` passed all 17 on most repeats. `parse_brl` was
    reworded before entering: it did not say whether ungrouped digits ('1234') are valid.
  - Tiers are the author's tagging, to be checked against the next anchor run.
- `rag/answer_absent`: no longer forbids citations. In the first anchor run `z-ai/glm-5.3-flash` answered right
  in every repeat ("It is not in the document") but cited passages to show what the document does cover, and
  failed. `ok` (the answer says the information is absent) and `forbidden` (no amount, no number of 3 or more
  digits) already fail an invented value, cited or not. `no_citations` had no other case and was removed.
- All batteries: every case gets a `tier` (`easy`, `medium`, `hard`), tagged by hand before any anchor run (best
  effort; to be revisited with the first pruning report). No case removed.
- New reference battery `coding_public` (`cases/coding_public/`): 5 HumanEval and 5 MBPP (sanitized) problems, with
  `source` and `license` on every case and the attribution in `cases/coding_public/NOTICE.md`. Not part of the
  verdict.
