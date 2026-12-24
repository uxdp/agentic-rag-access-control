# Security audit, 24 December 2026

The code was written with Claude Code, in one session. For the audit I used **another model in a new session** (Claude Sonnet), with read-only access and one instruction: be a strict senior security engineer, look for flaws, exposed keys and infinite loops, and prove what you claim. It had not written the code, so it had nothing to defend.

The part that matters most held: a forbidden passage never reaches the model, and a forged token is refused. The problems were around it. All 34 tests passed at the time, which is the reason I ask for an audit on top of the tests.

| Found | What could happen | Now | Test |
|---|---|---|---|
| Indexing emptied the search before reading the documents | An empty folder or a failure halfway left the assistant with nothing | The new index is prepared first, then replaces the old one | `test_empty_folder_keeps_the_old_index`, `test_embedding_failure_during_indexing_keeps_the_old_index` |
| The evaluation could empty the real Qdrant server | It used `QDRANT_URL` when it was set | The evaluation always runs in memory | `test_the_evaluation_never_touches_the_real_server` |
| The quote check was too easy to pass | The letter "e" counted as a quote, and "1" as part of "3.1" | At least two words, and whole numbers | `test_one_letter_is_not_a_proof`, `test_part_of_a_number_is_not_a_proof` |
| The chat key was also sent to the embedding server | Two providers, one key | Two keys | none, read [`setup.py`](../src/access_rag/setup.py) |
| No key for the Qdrant server | Anyone on the network could read every document | `QDRANT_API_KEY` | none, read [`setup.py`](../src/access_rag/setup.py) |
| A half-configured login fell back to the demo one | The demo key would open real documents | Refused | `test_half_configured_login_does_not_fall_back_to_the_demo` |
| The demo key could be read by other users of the machine | They could sign their own token | Readable by its owner only | `test_the_demo_key_is_readable_by_its_owner_only` |
| An empty or broken model answer stopped the program | The person saw a technical error | "Not available right now", which is not the same sentence as "not found" | `test_unreadable_model_answer_becomes_one_known_error`, `test_a_failure_does_not_look_like_a_missing_document` |
| "C# and Python" was cut in two, and two sections with the same name replaced each other | Text missing from the search, without a warning | Only real headings cut, and a duplicate name stops the indexing | `test_a_hash_inside_a_sentence_does_not_cut_the_section`, `test_two_sections_with_the_same_name_are_refused` |

No key was found in the code or in its history. No infinite loop either: two rounds, then an honest "I can't find this".

## Known, and not fixed here

- **A real quote can still support a wrong conclusion.** The evaluation shows one case.
- **Replacing the index takes a moment.** On a server, a question asked at that instant could find nothing.
- **A token on the command line stays in the shell history.** `ACCESS_RAG_TOKEN` avoids it.
- **LangSmith receives the questions and the passages** if you turn it on. It is off by default.
