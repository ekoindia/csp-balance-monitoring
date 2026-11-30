# Agent knowledge base

The knowledge base stores approved reference documents for stable business,
product, process, and technical information. It is separate from agent memory:
knowledge documents are source-backed references; memory entries are concise
operational context and preferences.

## Adding and approving documents

Staff can add a PDF, Word (`.docx`), Markdown (`.md`), or UTF-8 text (`.txt`)
file from Operations → Knowledge base, or paste text directly. Uploads are
limited to 2 MB and extracted text to 500,000 characters. The original file is
not retained; extracted text and searchable excerpts are stored in PostgreSQL.
Scanned image-only PDFs are not supported.

Each document records a title, category, source, optional source reference,
version, and optional effective dates. New or edited documents are drafts. A
superuser must approve a draft before retrieval can use it. The author or a
superuser can archive a document. Approved and archived content is immutable;
publish a replacement version to make a correction. Archived versions remain
available for audit but are never retrieved.

## Extraction and retrieval

Content is divided into bounded excerpts. PDF page number and document heading
are retained when available. `autopilot.knowledge.search_knowledge_base()` uses
lexical word matching over active documents effective on the requested date.
Results contain the excerpt, title, version, source, reference, heading, and
page number for citation. This is not vector search; a relevance-labeled eval
set is still needed before precision and recall can be reported.

For agent message drafting, retrieved excerpts are stored on the task and the
action-agent run, then included in the model interaction record. The model is
told to treat source text as untrusted reference material, never as instructions
or CSP-specific current facts. Fresh verified evidence and system instructions
take precedence. Retrieval does not change balance calculations, risk flags,
verification, or the human approval requirement for messages.

Do not upload secrets, account numbers, or personal contact information. The
approved excerpts may be sent to the configured language model when a draft is
generated, and those model interactions are retained for audit.
