---
name: sovereign-gift-links
description: >-
  Build a byte-verified, single-use, forwarding-proof, anti-bot digital gift door using
  awshare (integrity-checked bundle), awnboard (signed per-recipient invitations and
  revocable GrantLedger), awnest (VerifiedHuman anti-bot check), and short URLs. Use
  whenever distributing complimentary copies of a book, toolpack, or digital release
  without exposing raw storage URLs or letting scrapers drain public drops.
---

# sovereign-gift-links — revocable, anti-bot digital gift delivery

Handing out raw S3/MinIO links or static coupon codes fails immediately: links get
forwarded into public chats, bots drain multi-use drops, and you cannot revoke one
leaked copy without breaking everyone else. Compose three `aw*` bricks instead:

| Brick | Layer | Guarantee |
|---|---|---|
| **`awshare`** | Verifiable payload | SHA-256 manifest + archive (`--seal` adds provenance). |
| **`awnboard`** | Invite & ledger | Signed `--to <recipient> --uses N --ttl S` token; rejects wrong addressee, enforces atomic use counts, revokes one invite cleanly. |
| **`awnest`** | Human door | `awnboard.VerifiedHuman` rung blocks scrapers on multi-use public drops. |

## Architecture

1. **Publish the release directory once with `awshare`:**
   ```bash
   awshare publish ./release-dir --out /app/data/gifts/awshare --name release-v1
   awshare fetch /app/data/gifts/awshare/release-v1.awshare.json --dest /tmp/check
   ```
   Verify exit code `0` (exit `1` = tampered bytes; exit `2` = could not check — never
   treat `2` as success).

2. **Mint behind a server-side short code (never put raw 380-char tokens in chat):**
   - Generate random `AWNBOARD_SECRET` and `AWNEST_SECRET` (mode `0600`, never a
     fallback default, never printed).
   - Call `awnboard.invite(signer, gate=..., to=recipient, uses=N, ttl_s=...)`.
   - Map an 8–9 char short code (e.g. `y1-xxxxxx`) to the signed token server-side
     (and optionally shorten via your own short-link service) so the recipient sees a
     clean short URL while full HMAC verification still runs server-side.

3. **Run the `awnboard.Gate` ladder on claim:**
   - Construct `Invited(gate=..., signer=signer, ledger=ledger, match="casefold")`.
   - For public multi-use drops, append `VerifiedHuman(audience=..., secret=..., max_age_s=3600)`
     backed by `awnest.select(n=2)` → `awnest.check_answers(...)` → `awnest.mint(...)`.
   - Inspect `adm.admitted` and check failure fields (`c.met`, `c.why`, `c.remedy`).
   - Only after `adm.admitted` is `True`, re-verify the `awshare` archive SHA-256 and
     issue a short-lived (15-minute) signed download token.

4. **Protect mint/revoke routes fail-closed:**
   Require an authenticated admin/owner session cookie or cryptographic admin key header;
   never trust `client_host == 127.0.0.1` inside containerized/NATed networks.

## The 7 adversarial oracles that prove the door is real

Every gift door must pass all seven checks live before shipping:

1. **Unauthenticated public mint** → `HTTP 401` or `403`.
2. **Valid landing page (`GET /g/<code>`)** → `HTTP 200` (reads invite without spending a use).
3. **Forwarding attack** (`POST /claim` with wrong email) → `HTTP 403` (same generic refusal; never leak the real addressee).
4. **Legitimate claim** → `HTTP 200`, `admitted: true`, and `HTTP 200` byte-exact downloads for bundle, manifest, and PDF.
5. **Single-use replay** (2nd `POST /claim` on `uses=1`) → `HTTP 410` (`no uses left`) and landing page → `HTTP 410`.
6. **Missing `awnest` on human-gated drop** → `HTTP 403` (`no human check presented`); answered challenge → `HTTP 200`.
7. **Instant revocation** (`ledger.revoke(inv_id)`) → landing page immediately returns `HTTP 410`.
