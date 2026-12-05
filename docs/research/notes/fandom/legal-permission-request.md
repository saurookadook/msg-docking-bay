# Draft: API permission request to Fandom Legal

- **To:** `legal@fandom.com`
- **Status:** Draft. Not sent yet.
- **Before sending:** fill in the bracketed items.

## Background

The request in [`api-permission-request.md`](api-permission-request.md) went to Fandom Support. The
text actually sent was edited by hand and differs from that draft. Support replied with:

- A link to [I want to reuse text or images from a Fandom wiki][reuse]. That page covers license
  reuse only: Creative Commons text may be reused with attribution on every use and a link back to
  the article, and images are uploaders' to license, not Fandom's. It says nothing about automated
  access.
- A referral to `legal@fandom.com` for "more specific cases—such as those involving the use of an
  API".

Support did not grant or refuse permission, and did not answer the question about dump refreshes.
Until Legal replies, ingestion stays on the hand-downloaded dump (ADR 0002).

[reuse]: https://support.fandom.com/hc/en-us/articles/360035075654-I-want-to-reuse-text-or-images-from-a-Fandom-wiki

---

**Subject:** Written permission request: low-rate, read-only api.php access to the Gundam Wiki
[(Support ticket #1427741)]

Hello,

Fandom Customer Support suggested I contact you directly [(ticket #1427741)](https://support.fandom.com/hc/requests/1427741). I'm asking for written
permission, as the [User Conduct](https://www.fandom.com/terms-of-use#User_conduct) section of the [Terms of Use](https://www.fandom.com/terms-of-use) requires for automated access, to read the [Gundam Wiki](https://gundam.fandom.com/) through `api.php`.

**About the project:**

[msg-docking-bay](https://github.com/saurookadook/msg-docking-bay) is an open-source fan catalog of Gundam mobile suits that I build in my spare time. It has no ads, no paywall, and no revenue. Until I have your answer, it uses only the public database dump, downloaded by hand, and makes no automated requests to Fandom.

For transparency: on October 31, 2026, while checking feasibility, I sent about 20 slow, identified, read-only requests to `gundam.fandom.com/api.php`. I then read your Terms of Use and stopped, and I have made no automated requests since.

**What I'd like to do:**

- **Initial load:** a few Semantic MediaWiki `action=ask` queries for infobox fields, plus about 80 batched `prop=revisions` calls (50 titles each) for the wikitext of mobile weapon pages.
- **Updates:** about once a week, `list=recentchanges` to find changed pages, then fetch only those pages.
- **Rate:** one request at a time, about one per second, honoring `Retry-After` and stopping on any error or bot challenge. No HTML scraping, no login, no edits.
- **Identification:** every request sends this User-Agent:
  `msg-docking-bay-ingest/<version> (+https://github.com/saurookadook/msg-docking-bay) httpx/<version>`

**How the content is used:**

- Specifications and relationships are stored in the project's own database and served from there. Visitors never trigger requests to Fandom.
- Each record links to its source article and revision, credits the Gundam Wiki contributors, and follows the wiki's CC BY-SA license, including share-alike for any derived text, as described in Fandom's reuse guidance.
- No images or other media are copied, and no article prose is reproduced.
- The content is not used to train or fine-tune any AI or machine-learning model.

**What I'm asking:**

1. Written permission for the access described above, under any conditions you'd like to set: a lower rate, specific endpoints, a required User-Agent, or a bot account.
2. If you can't grant that, confirmation that working from the public database dump is acceptable, and whether you'd recommend requesting regular dump refreshes instead.

I'll keep your reply with the project's documentation. Thank you for your time.

Best regards,
