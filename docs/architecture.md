# Architecture

## The flow

```mermaid
flowchart LR
    Q[Question] --> S
    U[User roles, from the login] --> S[search in Qdrant, filtered by role]
    S --> L[draft an answer with quotes]
    L -- not found, new query --> S
    L -- found --> V{check: is each quote real?}
    V -- no, with the reason --> S
    V -- yes --> A[answer with sources]
    L -- 2 rounds --> N["I can't find this"]
    V -- 2 rounds --> N
```

## Choices, and what I turned down

**The access filter runs in the search.** The tempting shortcut is to search everything and tell the model "do not reveal HR documents". A prompt is not a permission. Here Qdrant applies the filter, so a passage the user may not read never enters the prompt. The model cannot leak what it never saw.

**Roles come from a signed token.** The token is checked before anything else: signature, expiry, issuer, and the application it was made for. The algorithm is fixed in the code, because a token that chooses how it is checked can choose "no check".

**A token lives one hour.** Someone who loses a role keeps it until their token expires. Shorter is safer, and asks people to log in more often.

**Filter during the search, not after.** Taking the top 4 and then removing the forbidden ones can leave nothing, even when a readable document answers the question.

**A document without roles stops the ingestion.** The other choice, treating it as public, turns one forgotten line into a leak.

**One piece per section.** These documents have short sections that each answer one question. A fixed-size cut would split some of them. On long PDFs I would choose differently.

**Quotes checked by code.** The model must copy the words that prove its answer. A few lines of Python then look for those words in the passage, and check that every number in the answer appears in a quote. A quote needs at least two words, because one letter can be found anywhere. It is cheap, exact, and needs no second model.

**What that check does not catch.** A real quote can support a wrong conclusion. That is why the evaluation compares answers with expected ones.

**"I can't find this" says the same thing in both cases.** Whether the document is missing or forbidden, the user reads the same sentence. Saying "you are not allowed to see this" already reveals that it exists.

**A failure has its own sentence.** When the model or the search is down, the assistant says it is not available. Answering "I can't find this" would make people believe the document does not exist.

**LlamaIndex for ingestion and search, plain Python for the loop.** The loop is about 20 lines. A framework there would hide the part worth reading.

## What is missing before production

- A connection to the real login: the address of its public keys goes in `SSO_JWKS_URL`. Some providers name the roles differently, such as `groups`.
- Removing a user's access when they change jobs: done at the source, then re-indexed.
- PDF, Word and scanned documents. This demo reads Markdown.
- A payload index on `roles` in a Qdrant server, for speed with many documents.
- A log of who asked what, and how long it is kept.
