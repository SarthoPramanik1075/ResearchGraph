/**
 * The Tools Directory. Every fact here was read on the tool's official site on the
 * date in `checked`; anything the site didn't state is left out, never guessed.
 * Tools whose sites couldn't be read when checking are not listed. To update a tool,
 * read its site again, change the facts and the date.
 */

export const CATEGORIES = [
  { id: "search", label: "Search & discovery" },
  { id: "references", label: "Reference managers" },
  { id: "reading", label: "Reading & annotation" },
  { id: "maps", label: "Literature maps" },
  { id: "assistants", label: "AI research assistants" },
  { id: "writing", label: "Writing" },
  { id: "data", label: "Data & code" },
  { id: "extensions", label: "Browser extensions" },
  { id: "quality", label: "Journal & paper quality" },
] as const

export type CategoryId = (typeof CATEGORIES)[number]["id"]

/**
 * free: no paid plans stated. free_plan: a free plan plus paid plans.
 * paid: paid only (maybe a trial). not_stated: the site gives no price.
 */
export type PriceModel = "free" | "free_plan" | "paid" | "not_stated"

export type Tool = {
  slug: string
  name: string
  url: string
  category: CategoryId
  /** One line, for the card. */
  summary: string
  /** What it's for, in a few sentences. */
  purpose: string
  features: string[]
  price: PriceModel
  /** In plain words, as the site states it. Prices in "$" as shown on the site. */
  pricing: string
  openSource: boolean
  /** Shown when open source needs a qualifier. */
  openSourceNote?: string
  /** Only when the site itself advertises AI features. */
  ai: string | null
  alternatives: string[]
  /** Other facts worth knowing, such as supported browsers. */
  notes?: string[]
  /** ISO date the official site was read. */
  checked: string
}

const CHECKED = "2026-12-28"

export const TOOLS: Tool[] = [
  // --- Search & discovery --------------------------------------------------------
  {
    slug: "google-scholar",
    name: "Google Scholar",
    url: "https://scholar.google.com/",
    category: "search",
    summary: "Search scholarly literature across disciplines and sources.",
    purpose:
      "A search engine for scholarly literature: articles, theses, books, abstracts and court opinions, from many publishers and repositories.",
    features: [
      "Search scholarly literature from one place",
      "Explore related works, citations, authors and publications",
      "Find the full text through your library or on the web",
      "See who cites your publications with a public author profile",
    ],
    price: "not_stated",
    pricing: "The site doesn't state a price.",
    openSource: false,
    ai: null,
    alternatives: ["semantic-scholar", "openalex", "arxiv"],
    checked: CHECKED,
  },
  {
    slug: "semantic-scholar",
    name: "Semantic Scholar",
    url: "https://www.semanticscholar.org/",
    category: "search",
    summary: "AI-powered search over 200 million+ papers, from Ai2.",
    purpose:
      "A free research tool for scientific literature, run by Ai2 (the Allen Institute for AI), with AI-driven search and discovery.",
    features: [
      "AI-driven search and discovery",
      "Indexes over 200 million academic papers",
      "Academic Graph dataset and APIs for developers",
      "Semantic Reader for reading papers with context",
    ],
    price: "free",
    pricing: "Free, as the site describes itself.",
    openSource: false,
    ai: "AI-driven search and discovery tools",
    alternatives: ["google-scholar", "openalex", "semantic-reader"],
    checked: CHECKED,
  },
  {
    slug: "openalex",
    name: "OpenAlex",
    url: "https://openalex.org/",
    category: "search",
    summary: "A free and open catalogue of the world's research.",
    purpose:
      "A free and open catalogue of scholarly works, authors and institutions, built by a small nonprofit. ResearchGraph's own paper search uses it.",
    features: [
      "Data released under CC0",
      "Code described as open source",
      "Transparent governance",
      "PDF sync for Member+ and Partner accounts",
    ],
    price: "free_plan",
    pricing:
      "Every account gets $1 a day of free usage. More can be prepaid from $1, or bought as an annual subscription.",
    openSource: true,
    openSourceNote: "Open code; data under CC0",
    ai: null,
    alternatives: ["semantic-scholar", "google-scholar"],
    checked: CHECKED,
  },
  {
    slug: "arxiv",
    name: "arXiv",
    url: "https://arxiv.org/",
    category: "search",
    summary: "Open-access archive of preprints in CS, physics, maths and more.",
    purpose:
      "A free distribution service and open-access archive where researchers share preprints in physics, mathematics, computer science and related fields.",
    features: [
      "Free, open-access preprints",
      "Browse and search by subject",
      "API access for machines",
      "No fees for submitting articles",
    ],
    price: "free",
    pricing: "Free to read, and no fees for submitting.",
    openSource: false,
    ai: null,
    alternatives: ["semantic-scholar", "hugging-face-papers", "google-scholar"],
    checked: CHECKED,
  },
  {
    slug: "hugging-face-papers",
    name: "Hugging Face Papers",
    url: "https://huggingface.co/papers",
    category: "search",
    summary: "A community feed of trending ML papers.",
    purpose:
      "A community-driven feed of trending research papers on Hugging Face, by day, week or month. The old Papers with Code site now redirects here.",
    features: [
      "Daily, weekly and monthly trending papers",
      "Daily email of trending papers",
      "Community discussion on each paper",
    ],
    price: "not_stated",
    pricing:
      "No price is stated for Papers. Hugging Face's paid plans are for its other services.",
    openSource: false,
    ai: null,
    alternatives: ["arxiv", "semantic-scholar"],
    checked: CHECKED,
  },

  // --- Reference managers --------------------------------------------------------
  {
    slug: "zotero",
    name: "Zotero",
    url: "https://www.zotero.org/",
    category: "references",
    summary: "Free, open-source tool to collect, organise and cite research.",
    purpose:
      "A free, open-source app for collecting, organising, annotating, citing and sharing research.",
    features: [
      "Save sources with one click while browsing",
      "Organise with collections, tags and saved searches",
      "Cite in 9,000+ styles in Word, LibreOffice and Google Docs",
      "Optional sync of files and notes across devices",
    ],
    price: "free_plan",
    pricing:
      "The app is free, with 300 MB of free storage. More storage: 2 GB $20/year, 6 GB $60/year, unlimited $120/year.",
    openSource: true,
    ai: null,
    alternatives: ["mendeley", "jabref", "paperpile"],
    checked: CHECKED,
  },
  {
    slug: "mendeley",
    name: "Mendeley",
    url: "https://www.mendeley.com/",
    category: "references",
    summary: "Free reference manager with PDF reading and AI features.",
    purpose:
      "A free reference manager for organising PDFs and references, reading and annotating them, with AI features for asking questions of your library.",
    features: [
      "2 GB of free storage",
      "Organise PDFs with collections and tags",
      "Read, highlight and annotate PDFs",
      "“Ask my library” and the LeapSpace research companion",
    ],
    price: "free",
    pricing:
      "Free, with 2 GB of storage. The site's home page lists no paid plans.",
    openSource: false,
    ai: "Ask questions of your library; LeapSpace research companion",
    alternatives: ["zotero", "endnote", "readcube-papers"],
    checked: CHECKED,
  },
  {
    slug: "endnote",
    name: "EndNote",
    url: "https://endnote.com/",
    category: "references",
    summary: "Reference manager sold as a one-time licence.",
    purpose:
      "Long-standing reference management software, linked with Web of Science, now with an AI research assistant.",
    features: [
      "AI Research Assistant: chat with a document, key takeaways, translation",
      "Find a Journal: matches your manuscript to journals",
      "Cite from PDF; find reference updates and full text",
      "Web of Science citing articles and related records",
    ],
    price: "paid",
    pricing:
      "One-time licences: full $275, student $150 (eligibility checked), upgrade $125. A 30-day free trial.",
    openSource: false,
    ai: "AI Research Assistant for documents",
    alternatives: ["zotero", "mendeley", "paperpile"],
    checked: CHECKED,
  },
  {
    slug: "jabref",
    name: "JabRef",
    url: "https://jabref.org/",
    category: "references",
    summary: "Free, open-source reference manager built around BibTeX.",
    purpose:
      "A free, open-source reference manager with native BibTeX and BibLaTeX support, well suited to LaTeX writers.",
    features: [
      "Import 15+ formats; fetch data by DOI, ISBN, PubMed ID or arXiv ID",
      "Browser extension for one-click import",
      "Complete entries against curated catalogues; rename files by rules",
      "Cite in Word and LibreOffice",
    ],
    price: "free",
    pricing: "Free. No paid plans; donations are welcome.",
    openSource: true,
    ai: null,
    alternatives: ["zotero", "paperpile"],
    checked: CHECKED,
  },
  {
    slug: "paperpile",
    name: "Paperpile",
    url: "https://paperpile.com/",
    category: "references",
    summary: "Subscription reference manager for Google Docs and Word.",
    purpose:
      "A subscription reference manager for collecting, organising, reading, annotating and citing papers, with strong Google Docs support.",
    features: [
      "Save papers and PDFs in one click",
      "Library with duplicate detection and metadata fixes",
      "Read and annotate PDFs",
      "Cite in Word, Google Docs and BibTeX/LaTeX",
    ],
    price: "paid",
    pricing:
      "Paid plans (Regular, Expert) billed yearly, with a 30-day free trial and a 50% academic discount. Check the site for current prices.",
    openSource: false,
    ai: null,
    alternatives: ["zotero", "readcube-papers", "mendeley"],
    checked: CHECKED,
  },
  {
    slug: "readcube-papers",
    name: "ReadCube Papers",
    url: "https://about.readcube.com/",
    category: "references",
    summary: "Literature platform with search, alerts and AI chat with PDFs.",
    purpose:
      "A platform for discovering, organising, reading and citing research (formerly Papers), with AI answers from your library.",
    features: [
      "Full-text search across publications",
      "Saved searches that add new results to your library",
      "AI Assistant: chat with a PDF or your library",
      "SmartCite in Word and Google Docs",
    ],
    price: "paid",
    pricing:
      "No free plan; a 30-day trial. Essentials $10/user/month, Plus $20, Team $30 (cheaper yearly); Enterprise on request.",
    openSource: false,
    ai: "AI Assistant for PDFs and your library",
    alternatives: ["paperpile", "mendeley", "zotero"],
    checked: CHECKED,
  },

  // --- Reading & annotation ------------------------------------------------------
  {
    slug: "semantic-reader",
    name: "Semantic Reader",
    url: "https://www.semanticscholar.org/product/semantic-reader",
    category: "reading",
    summary: "Read papers with citation cards and summaries in line.",
    purpose:
      "An AI-augmented reader from Semantic Scholar that shows citation details, summaries and highlights while you read, mainly for arXiv papers.",
    features: [
      "Citation cards with TLDR summaries in line",
      "Table of contents for moving between sections",
      "Save papers to your library",
      "Highlight and annotate through Hypothesis",
    ],
    price: "free",
    pricing: "Part of Semantic Scholar, which describes itself as free.",
    openSource: false,
    ai: "Summaries, definitions and skimming highlights on some papers",
    alternatives: ["hypothesis", "semantic-scholar"],
    checked: CHECKED,
  },
  {
    slug: "hypothesis",
    name: "Hypothesis",
    url: "https://web.hypothes.is/",
    category: "reading",
    summary: "Annotate web pages and PDFs together with others.",
    purpose:
      "A social annotation platform for highlighting and commenting over web pages, PDFs and videos, used mostly in higher education.",
    features: [
      "Annotate web pages, online PDFs, videos and e-texts",
      "Reply to annotations and tag others",
      "Integrates with Canvas, Moodle, Blackboard and Brightspace",
      "Course-level reporting for institutions",
    ],
    price: "not_stated",
    pricing:
      "No prices on the site: institutions contact sales (enterprise licence or pay by seat).",
    openSource: false,
    ai: null,
    alternatives: ["semantic-reader", "zotero"],
    checked: CHECKED,
  },

  // --- Literature maps -----------------------------------------------------------
  {
    slug: "litmaps",
    name: "Litmaps",
    url: "https://www.litmaps.com/",
    category: "maps",
    summary: "Discover, visualise and monitor papers as maps.",
    purpose:
      "Literature review software that shows papers as citation maps, helps you find related work and alerts you to new papers.",
    features: [
      "Find relevant papers faster",
      "See research as a map",
      "Share maps with colleagues or advisors",
      "Automatic updates on new papers",
    ],
    price: "free_plan",
    pricing:
      "Free plan (small maps). Pro $10/month, or $120/year with an academic email. Team and Enterprise on request.",
    openSource: false,
    ai: null,
    alternatives: ["researchrabbit", "local-citation-network", "vosviewer"],
    checked: CHECKED,
  },
  {
    slug: "researchrabbit",
    name: "ResearchRabbit",
    url: "https://www.researchrabbit.ai/",
    category: "maps",
    summary: "Turn one paper into a map of related research.",
    purpose:
      "A literature discovery tool that maps papers from a seed paper and recommends related research as your collection grows.",
    features: [
      "Use one paper as a seed for a map of ideas",
      "Bring in your reference library",
      "Recommendations that learn from your collection",
      "Over 320 million papers",
    ],
    price: "free_plan",
    pricing:
      "Free forever plan. ResearchRabbit+ $10/month (yearly) or $12.50 (monthly); prices vary by country. Institutions on request.",
    openSource: false,
    ai: "Describes itself as an AI tool for literature reviews",
    alternatives: ["litmaps", "local-citation-network"],
    checked: CHECKED,
  },
  {
    slug: "vosviewer",
    name: "VOSviewer",
    url: "https://www.vosviewer.com/",
    category: "maps",
    summary: "Build and visualise bibliometric networks.",
    purpose:
      "Software for building and visualising bibliometric networks of journals, researchers or papers, and co-occurrence networks of terms.",
    features: [
      "Citation, co-citation, coupling and co-authorship networks",
      "Text mining for term co-occurrence maps",
      "VOSviewer Online for sharing visualisations",
      "Reads OpenAlex data (OQL support)",
    ],
    price: "not_stated",
    pricing: "Downloadable; the home page doesn't state a price.",
    openSource: false,
    ai: null,
    alternatives: ["litmaps", "local-citation-network"],
    checked: CHECKED,
  },
  {
    slug: "local-citation-network",
    name: "Local Citation Network",
    url: "https://localcitationnetwork.github.io/",
    category: "maps",
    summary: "Free, open-source citation networks from seed papers.",
    purpose:
      "A free web app that builds a citation network from your seed papers, using OpenAlex, Semantic Scholar, Crossref or Zotero data.",
    features: [
      "“Top cited” and “top citing” suggestions for missing papers",
      "Co-authorship network",
      "Export tables as CSV or RIS",
      "Bookmarklet for a paper's references in order",
    ],
    price: "free",
    pricing: "Free.",
    openSource: true,
    openSourceNote: "GPL-3",
    ai: null,
    alternatives: ["litmaps", "researchrabbit", "vosviewer"],
    checked: CHECKED,
  },

  // --- AI research assistants ----------------------------------------------------
  {
    slug: "elicit",
    name: "Elicit",
    url: "https://elicit.com/",
    category: "assistants",
    summary: "AI assistant for searching, summarising and reviewing papers.",
    purpose:
      "An AI research assistant for finding, summarising and extracting data from academic papers, including systematic reviews.",
    features: [
      "Search across 138 million+ papers",
      "Summaries and chat with papers",
      "Systematic review workflow (Pro)",
      "Import from Zotero",
    ],
    price: "free_plan",
    pricing:
      "Free Basic plan. Pro $49/user/month and Scale $229/user/month (billed yearly); Enterprise on request.",
    openSource: false,
    ai: "AI answers, research reports and custom extractions",
    alternatives: ["consensus", "undermind", "scite"],
    checked: CHECKED,
  },
  {
    slug: "consensus",
    name: "Consensus",
    url: "https://consensus.app/",
    category: "assistants",
    summary: "AI search engine that answers from peer-reviewed papers.",
    purpose:
      "An AI academic search engine that answers questions from peer-reviewed literature and shows how much studies agree.",
    features: [
      "Search 400 million+ papers",
      "Synthesised AI answers",
      "Consensus Meter for yes/no questions",
      "Export citations as RIS, BibTeX or CSV",
    ],
    price: "free_plan",
    pricing:
      "A free plan and paid plans for individuals and teams. Prices weren't readable on the site when checked.",
    openSource: false,
    ai: "AI answers from papers; chat with a paper",
    alternatives: ["elicit", "scite", "undermind"],
    checked: CHECKED,
  },
  {
    slug: "undermind",
    name: "Undermind",
    url: "https://undermind.ai/",
    category: "assistants",
    summary: "AI agent for deep literature searches and reports.",
    purpose:
      "An AI research assistant that searches the literature deeply, reads relevant papers in full and writes reports with citations.",
    features: [
      "Reviews thousands of papers; reads the relevant ones in full",
      "Research write-ups with checked citations",
      "Fetches open-access PDFs; upload the rest",
      "Reads figures",
    ],
    price: "free_plan",
    pricing:
      "Free plan for exploring. Pro $16/month and Team $15/person/month (billed yearly); Enterprise on request.",
    openSource: false,
    ai: "Deep search, chat, report writing, full-text reading",
    alternatives: ["elicit", "consensus"],
    checked: CHECKED,
  },
  {
    slug: "scite",
    name: "Scite",
    url: "https://scite.ai/",
    category: "assistants",
    summary: "See whether later studies support or contrast a claim.",
    purpose:
      "An AI platform for evaluating research with Smart Citations, which show whether citing papers support or contrast a finding.",
    features: [
      "AI Assistant with answers linked to sentences",
      "Full-text citation search across 300 million+ articles",
      "Smart Citations: supporting and contrasting",
      "Zotero plugin, browser extension and API",
    ],
    price: "paid",
    pricing:
      "No free plan; a 7-day free trial. Basic $12/month and Pro $40/month (billed yearly); Enterprise on request.",
    openSource: false,
    ai: "AI Assistant grounded in research",
    alternatives: ["consensus", "elicit"],
    checked: CHECKED,
  },
  {
    slug: "gemini-notebook",
    name: "Gemini Notebook (formerly NotebookLM)",
    url: "https://notebook.google/",
    category: "assistants",
    summary: "Google's AI notebook that answers from your own sources.",
    purpose:
      "A source-grounded AI assistant: add your papers and notes, then ask questions, with answers based on those sources.",
    features: [
      "Answers grounded in your sources",
      "Audio and video overviews, slides, mind maps and quizzes",
      "Reports and data tables from sources",
      "Organisation data not used to train the model",
    ],
    price: "not_stated",
    pricing:
      "A tier for personal projects, plus Google AI Plus, Pro and Ultra. The plans page shows no prices.",
    openSource: false,
    ai: "Gemini models, answers from your sources",
    alternatives: ["elicit", "undermind"],
    checked: CHECKED,
  },

  // --- Writing -------------------------------------------------------------------
  {
    slug: "overleaf",
    name: "Overleaf",
    url: "https://www.overleaf.com/",
    category: "writing",
    summary: "Online LaTeX editor for writing papers together.",
    purpose:
      "An online, collaborative LaTeX editor for writing and co-editing papers, theses and technical documents.",
    features: [
      "Visual editor and code editor",
      "Thousands of free templates",
      "Track changes (paid plans)",
      "Document history (paid plans)",
    ],
    price: "free_plan",
    pricing:
      "Free plan. Student $13/month or $98/year; Standard $25/month or $199/year; Pro $45/month or $399/year.",
    openSource: false,
    ai: "AI Assistant in the editor, with daily limits per plan",
    alternatives: ["typst"],
    checked: CHECKED,
  },
  {
    slug: "typst",
    name: "Typst",
    url: "https://typst.app/",
    category: "writing",
    summary: "Modern typesetting with instant preview, a LaTeX alternative.",
    purpose:
      "A markup-based typesetting system and web app for papers, theses and slides, with instant preview.",
    features: [
      "Instant preview as you type",
      "Convert LaTeX, Word and Markdown files",
      "Sync references with Zotero and Mendeley (Pro)",
      "Open-source compiler",
    ],
    price: "free_plan",
    pricing:
      "Free plan. Pro $7.99/month; Teams $19.99/seat/month (from 3 people). Yearly billing 16% off.",
    openSource: true,
    openSourceNote: "The compiler is open source; the web app is not",
    ai: null,
    alternatives: ["overleaf"],
    checked: CHECKED,
  },
  {
    slug: "languagetool",
    name: "LanguageTool",
    url: "https://languagetool.org/",
    category: "writing",
    summary: "Grammar, spelling and style checker in many languages.",
    purpose:
      "An AI-based grammar, spelling and style checker for many languages, with add-ons for browsers and editors.",
    features: [
      "Grammar, punctuation and spelling checks",
      "Style suggestions for wordiness and overused phrases",
      "AI paraphrasing",
      "Browser, Word, Google Docs and desktop apps",
    ],
    price: "free_plan",
    pricing:
      "Free Basic plan, plus Premium and Teams. Premium prices didn't display on the site when checked.",
    openSource: false,
    ai: "AI-based checking and paraphrasing",
    alternatives: ["grammarly", "deepl-write", "overleaf"],
    checked: CHECKED,
  },
  {
    slug: "grammarly",
    name: "Grammarly",
    url: "https://www.grammarly.com/",
    category: "writing",
    summary: "Grammar, tone and clarity help, with AI rewriting.",
    purpose:
      "An AI writing assistant that checks grammar and clarity, suggests tone changes and rewrites paragraphs, in the apps where you write.",
    features: [
      "Proofreading for grammar, structure and clarity",
      "Tone suggestions and paragraph rewrites",
      "Paraphrasing tool and citation generator",
      "Plagiarism and AI-text detection (Pro plan)",
    ],
    price: "free_plan",
    pricing:
      "Free plan (100 AI prompts a month). Pro $12 per member per month, billed annually. Enterprise: contact sales.",
    openSource: false,
    ai: "AI rewriting, AI prompts, an AI detector and a humanizer",
    alternatives: ["languagetool", "prowritingaid", "trinka"],
    notes: [
      "Desktop app for Windows and Mac; extensions for Chrome, Safari, Firefox and Edge; Word and Google Docs",
    ],
    checked: "2026-12-29",
  },
  {
    slug: "paperpal",
    name: "Paperpal",
    url: "https://paperpal.com/",
    category: "writing",
    summary: "AI writing help built for academic papers.",
    purpose:
      "An AI writing tool for academic research: language and grammar checks, paraphrasing in an academic tone, citations and checks before journal submission.",
    features: [
      "Academic grammar checks and AI paraphraser",
      "Plagiarism check",
      "Citations in many styles and chat with PDFs",
      "Pre-submission checks for journals",
    ],
    price: "not_stated",
    pricing:
      "Offers a free try. Plan names and prices weren't shown on the pricing page when checked.",
    openSource: false,
    ai: "AI writing assistant, paraphraser, proofreader and AI detector",
    alternatives: ["trinka", "grammarly"],
    notes: [
      "Word add-in; Chrome and Edge extensions that work in Google Docs and Overleaf",
    ],
    checked: "2026-12-29",
  },
  {
    slug: "trinka",
    name: "Trinka",
    url: "https://www.trinka.ai/",
    category: "writing",
    summary: "Grammar and integrity checks for academic and technical writing.",
    purpose:
      "An AI writing assistant designed for academic and technical writing, with grammar checks, paraphrasing, plagiarism and AI-text detection, and citation checks.",
    features: [
      "Grammar and language checks, including Word and LaTeX files",
      "Paraphraser and AI-assisted writing",
      "Plagiarism check and AI detector",
      "Citation checker and a check for references that don't exist",
    ],
    price: "free_plan",
    pricing:
      "Free Basic plan (5,000 words of writing help a month, 5 AI requests, 4 credits). Paid Premium plans; a Confidential Data plan at $41.67 a month, billed annually. Institutions: request a quote.",
    openSource: false,
    ai: "AI writing, paraphrasing and an AI detector",
    alternatives: ["paperpal", "grammarly"],
    notes: [
      "Word add-ins for Windows and Mac; Chrome, Firefox and Edge extensions",
    ],
    checked: "2026-12-29",
  },
  {
    slug: "deepl-write",
    name: "DeepL Write",
    url: "https://www.deepl.com/write",
    category: "writing",
    summary: "AI rewriting for clearer, more natural text.",
    purpose:
      "An AI writing companion from DeepL that corrects spelling, grammar and punctuation and suggests other words, sentences and tones.",
    features: [
      "Spelling, grammar and punctuation fixes",
      "Click a word to rephrase the sentence",
      "Choice of writing style and tone",
    ],
    price: "not_stated",
    pricing:
      "Write Pro is an add-on at €6.99 per user a month, billed annually (VAT included). What free use of Write includes wasn't stated on the pages read.",
    openSource: false,
    ai: "AI-powered writing suggestions",
    alternatives: ["grammarly", "languagetool"],
    notes: [
      "Chrome, Firefox and Edge extensions; Word add-in; desktop and mobile apps",
    ],
    checked: "2026-12-29",
  },
  {
    slug: "prowritingaid",
    name: "ProWritingAid",
    url: "https://prowritingaid.com/",
    category: "writing",
    summary: "Grammar checker and detailed writing reports.",
    purpose:
      "A grammar checker and editing tool that produces reports on style and readability and suggests rephrasings.",
    features: [
      "Grammar, spelling and punctuation checks",
      "Writing reports on style and readability",
      "Rephrase suggestions",
      "Thesaurus and word explorer",
    ],
    price: "free_plan",
    pricing:
      "Free plan (suggestions on 500 words at a time, 10 rephrases a day). Premium $10 a month billed yearly ($120) or $30 monthly; Premium Pro $12 a month billed yearly ($144) or $36 monthly; one-time licences $399 and $699.",
    openSource: false,
    ai: "Some features use assistive AI",
    alternatives: ["grammarly", "hemingway-editor"],
    notes: [
      "Works in Word, Google Docs, Scrivener, and Chrome, Firefox and Edge",
    ],
    checked: "2026-12-29",
  },
  {
    slug: "hemingway-editor",
    name: "Hemingway Editor",
    url: "https://hemingwayapp.com/",
    category: "writing",
    summary: "Highlights long, hard-to-read sentences.",
    purpose:
      "An editor that marks wordy and hard-to-read sentences, adverbs and passive voice, so writing becomes shorter and clearer.",
    features: [
      "Highlights hard and very hard sentences",
      "Flags adverbs, passive voice and complicated words",
      "AI sentence rewrites and tone options (Plus)",
      "Desktop app that works offline",
    ],
    price: "paid",
    pricing:
      "Hemingway Editor Plus from $8.33 a month ($100 billed annually), with a 2-week free trial and no card required. Desktop app Hemingway Editor 3: $19.99, one-time, without the AI features.",
    openSource: false,
    ai: "AI sentence rewrites and synonym suggestions (Plus)",
    alternatives: ["prowritingaid", "grammarly"],
    notes: [
      "The site also links to free online tools; their limits weren't stated",
    ],
    checked: "2026-12-29",
  },

  // --- Data & code ---------------------------------------------------------------
  {
    slug: "google-colab",
    name: "Google Colab",
    url: "https://colab.research.google.com/",
    category: "data",
    summary: "Hosted Jupyter notebooks with free GPU access.",
    purpose:
      "A hosted Jupyter notebook service that needs no setup and gives free access to computing, including GPUs and TPUs, within limits.",
    features: [
      "Notebooks in Google Drive or from GitHub, shared like Google Docs",
      "Free GPUs and TPUs, subject to availability",
      "Standard .ipynb notebook format",
      "AI chat, code generation and a data science agent",
    ],
    price: "free_plan",
    pricing:
      "Free to use, with limits. Paid: Colab Pro, Pro+ and pay-as-you-go; prices are on the sign-up page.",
    openSource: false,
    ai: "Gemini chat, code generation and agent",
    alternatives: ["jupyter", "hugging-face"],
    checked: CHECKED,
  },
  {
    slug: "jupyter",
    name: "Jupyter",
    url: "https://jupyter.org/",
    category: "data",
    summary: "Free software for interactive notebooks in 40+ languages.",
    purpose:
      "Free software and open standards for interactive computing: Jupyter Notebook, JupyterLab and JupyterHub.",
    features: [
      "40+ languages, including Python, R and Julia",
      "JupyterHub for classes and labs",
      "Open notebook format (JSON)",
      "Rich output: HTML, images, video, LaTeX",
    ],
    price: "free",
    pricing: "Free software. No paid plans.",
    openSource: true,
    openSourceNote: "Free software",
    ai: null,
    alternatives: ["google-colab"],
    checked: CHECKED,
  },
  {
    slug: "hugging-face",
    name: "Hugging Face",
    url: "https://huggingface.co/",
    category: "data",
    summary: "Hub for ML models, datasets and demo apps.",
    purpose:
      "A platform where the machine-learning community hosts and shares models, datasets and apps.",
    features: [
      "Unlimited public models, datasets and apps",
      "Spaces for demos, with free basic CPU",
      "One API for 45,000+ models",
      "Team and Enterprise features",
    ],
    price: "free_plan",
    pricing:
      "Free public hub. PRO $9/month; Team $20/user/month; Enterprise from $500/month per user; compute billed by use.",
    openSource: false,
    ai: "Hosts and serves AI models",
    alternatives: ["google-colab", "weights-and-biases", "zenodo"],
    checked: CHECKED,
  },
  {
    slug: "weights-and-biases",
    name: "Weights & Biases",
    url: "https://wandb.ai/",
    category: "data",
    summary: "Experiment tracking and evaluation for ML and AI apps.",
    purpose:
      "A platform for tracking ML experiments and evaluating AI applications, now part of CoreWeave.",
    features: [
      "Experiment tracking and sweeps",
      "Model registry and artifacts",
      "Weave: traces and evaluations for AI apps",
      "ISO 27001 certified, per the site",
    ],
    price: "not_stated",
    pricing: "Not checked: the pricing page now moves to CoreWeave's site.",
    openSource: false,
    ai: "Tracing and evaluation for AI apps",
    alternatives: ["hugging-face"],
    checked: CHECKED,
  },
  {
    slug: "zenodo",
    name: "Zenodo",
    url: "https://zenodo.org/",
    category: "data",
    summary: "Share datasets and code with a DOI, run by CERN.",
    purpose:
      "A research repository built and run by CERN and OpenAIRE, where every upload of data, software or papers gets a DOI.",
    features: [
      "A DOI for every upload",
      "Open or restricted access",
      "Versions of datasets and software",
      "GitHub and GitLab integration",
    ],
    price: "not_stated",
    pricing: "The home page doesn't state a price.",
    openSource: false,
    ai: null,
    alternatives: ["hugging-face"],
    checked: CHECKED,
  },
  // --- Browser extensions --------------------------------------------------------
  {
    slug: "zotero-connector",
    name: "Zotero Connector",
    url: "https://www.zotero.org/download/connectors",
    category: "extensions",
    summary: "Save a paper and its PDF to Zotero in one click.",
    purpose:
      "The browser extension for Zotero: it saves references, metadata, PDFs and web pages from your browser into the Zotero app.",
    features: [
      "One click finds a page's bibliographic details and saves them",
      "Saves an accessible or open-access PDF on many sites",
      "Add items by DOI, ISBN, PubMed ID or arXiv ID",
      "Optional snapshots of web pages",
    ],
    price: "free",
    pricing: "Part of Zotero, which is free.",
    openSource: false,
    ai: null,
    alternatives: ["zotero", "endnote-click"],
    notes: ["Works in Chrome, Firefox, Edge and Safari."],
    checked: CHECKED,
  },
  {
    slug: "unpaywall",
    name: "Unpaywall",
    url: "https://unpaywall.org/",
    category: "extensions",
    summary: "Finds a legal free copy of the paper you're looking at.",
    purpose:
      "A browser extension that checks, as you browse, whether a free and legal full-text copy of a research article exists, such as an author's own manuscript on a university server.",
    features: [
      "Searches an index of 20 million free, legal full-text PDFs",
      "A green tab links straight to the free copy",
      "Finds author manuscripts on university and government servers",
      "Leaves out copies posted without the publisher's permission",
    ],
    price: "not_stated",
    pricing:
      "No price stated on its Chrome Web Store listing (its own site couldn't be read when checked).",
    openSource: false,
    ai: null,
    alternatives: ["endnote-click", "libkey-nomad", "google-scholar-button"],
    notes: ["Checked on its Chrome Web Store listing."],
    checked: CHECKED,
  },
  {
    slug: "libkey-nomad",
    name: "LibKey Nomad",
    url: "https://thirdiron.com/downloadnomad/",
    category: "extensions",
    summary: "One click to your library's full text, or an open-access copy.",
    purpose:
      "A browser extension that links articles you find on the open web (PubMed, Wikipedia, search engines) to your library's subscriptions or to open-access copies.",
    features: [
      "One-click full text from your library or open access",
      "Works on PubMed, Wikipedia and many other sites",
      "Libraries can install it for all their computers",
      "Nomad++ adds library chat and export to Zotero, Mendeley and EndNote",
    ],
    price: "not_stated",
    pricing:
      "No price stated. It works through your library: your institution must take part.",
    openSource: false,
    ai: null,
    alternatives: ["endnote-click", "unpaywall"],
    notes: [
      "Needs your library's access to show subscribed papers.",
      "Works in Chrome, Edge, Firefox, Brave, Vivaldi and Safari.",
    ],
    checked: CHECKED,
  },
  {
    slug: "endnote-click",
    name: "EndNote Click",
    url: "https://click.endnote.com/",
    category: "extensions",
    summary: "Free plugin: one-click PDFs through your library or open access.",
    purpose:
      "A free browser plugin (formerly Kopernio) that finds the full-text PDF of a paper, first through your library's subscriptions and then through open access.",
    features: [
      "Uses your library's subscriptions first, then open access",
      "One-click PDF button on article pages",
      "Works from search pages such as Web of Science and PubMed",
      "Works on thousands of academic sites",
    ],
    price: "free",
    pricing:
      "Free to install. (The EndNote reference manager is sold separately.)",
    openSource: false,
    ai: null,
    alternatives: ["libkey-nomad", "unpaywall", "endnote"],
    notes: ["Subscribed papers need your library's access."],
    checked: CHECKED,
  },
  {
    slug: "google-scholar-button",
    name: "Google Scholar Button",
    url: "https://chromewebstore.google.com/detail/google-scholar-button/ldipcbpaocekfooobnbcddclnhejkcpn",
    category: "extensions",
    summary: "Google Scholar from any page: full text, citations, library.",
    purpose:
      "A browser button that takes the paper title you select to Google Scholar, finds full text on the web or in your library, and formats citations.",
    features: [
      "Find full text on the web or in your library for a selected title",
      "Turn a web search into a Scholar search, with the top 3 results",
      "Copy a formatted citation",
      "Save articles to your Scholar library",
    ],
    price: "not_stated",
    pricing: "No price stated on its Chrome Web Store listing.",
    openSource: false,
    ai: null,
    alternatives: ["unpaywall", "google-scholar"],
    notes: [
      "Library links work best on campus; off campus they may need your library's proxy.",
    ],
    checked: CHECKED,
  },
  // --- Journal & paper quality ---------------------------------------------------
  {
    slug: "citescore",
    name: "CiteScore (Scopus)",
    url: "https://www.elsevier.com/products/scopus/metrics/citescore",
    category: "quality",
    summary:
      "Citation metrics for journals and conference proceedings, free on Scopus.",
    purpose:
      "Elsevier's CiteScore metrics, calculated from Scopus data, help you judge journals, book series and conference proceedings by how often their papers are cited.",
    features: [
      "Covers journals, book series and conference proceedings in 334 disciplines",
      "Compare up to 10 sources side by side",
      "Also shown in ScienceDirect and Elsevier's Journal Insights",
      "The data behind each score can be checked without a subscription",
    ],
    price: "free",
    pricing: "CiteScore metrics are free on Scopus, as the page states.",
    openSource: false,
    ai: null,
    alternatives: ["journal-citation-reports", "google-scholar-metrics"],
    checked: CHECKED,
  },
  {
    slug: "journal-citation-reports",
    name: "Journal Citation Reports",
    url: "https://clarivate.com/academia-government/scientific-and-academic-research/research-funding-analytics/journal-citation-reports/",
    category: "quality",
    summary: "Clarivate's Journal Impact Factor for 22,000+ journals.",
    purpose:
      "Clarivate's journal reports, built around the Journal Impact Factor (JIF), for comparing journals within a discipline.",
    features: [
      "Journal Impact Factor, with open-access statistics",
      "Compare a journal with others in its research category",
      "2026 release: 22,643 journals in 254 categories",
      "Links to the citing articles in Web of Science",
    ],
    price: "not_stated",
    pricing:
      "No price on the page; it offers “Contact sales”. Many universities give access to their members.",
    openSource: false,
    ai: null,
    alternatives: ["citescore", "google-scholar-metrics"],
    checked: CHECKED,
  },
  {
    slug: "google-scholar-metrics",
    name: "Google Scholar Metrics",
    url: "https://scholar.google.com/citations?view_op=top_venues",
    category: "quality",
    summary: "Top journals and conferences by h5-index, by field.",
    purpose:
      "Rankings of journals and conferences by their h5-index: how widely their recent papers are cited, browsable by research area.",
    features: [
      "h5-index and h5-median for each publication",
      "Top 100 per area, e.g. Engineering & Computer Science",
      "Includes major CS conferences, not only journals",
      "Click an h5-index to see the papers behind it",
    ],
    price: "not_stated",
    pricing: "The site doesn't state a price.",
    openSource: false,
    ai: null,
    alternatives: ["core-conference-rankings", "citescore"],
    notes: ["Covers papers published 2020–2024 (metrics as of July 2025)."],
    checked: CHECKED,
  },
  {
    slug: "core-conference-rankings",
    name: "CORE Conference Rankings",
    url: "https://www.core.edu.au/conference-portal",
    category: "quality",
    summary: "A*, A, B, C ranks for computer science conferences.",
    purpose:
      "Rankings of computing conferences (A* flagship, A, B, C), widely used in computer science, where conferences matter as much as journals.",
    features: [
      "Ranks: A* (flagship), A, B and C",
      "Based on citations, acceptance rates and the people running each conference",
      "Re-ranked in regular rounds",
      "Journal rankings stopped in 2022: conferences only",
    ],
    price: "not_stated",
    pricing: "The page doesn't state a price.",
    openSource: false,
    ai: null,
    alternatives: ["google-scholar-metrics"],
    checked: CHECKED,
  },
  {
    slug: "doaj",
    name: "DOAJ",
    url: "https://doaj.org/",
    category: "quality",
    summary: "Directory of open access journals that meet quality criteria.",
    purpose:
      "The Directory of Open Access Journals: a non-profit index of peer-reviewed open access journals that meet its inclusion criteria. Useful for checking an open access journal is genuine.",
    features: [
      "Journals listed only if they meet its inclusion criteria",
      "All disciplines, countries and languages",
      "Services and metadata open to everyone",
      "Run by a non-profit foundation",
    ],
    price: "free",
    pricing: "Open to everyone, as the site states.",
    openSource: false,
    ai: null,
    alternatives: ["think-check-submit"],
    checked: CHECKED,
  },
  {
    slug: "think-check-submit",
    name: "Think. Check. Submit.",
    url: "https://thinkchecksubmit.org/",
    category: "quality",
    summary: "Checklist to tell a trustworthy journal from a predatory one.",
    purpose:
      "A cross-sector initiative with checklists for deciding whether a journal or book publisher is trustworthy before you read, cite or submit to it.",
    features: [
      "Journal checklist, interactive or as a PDF",
      "Checklist for books and chapters",
      "Videos and checklists in many languages",
      "A checklist, not a ranking",
    ],
    price: "not_stated",
    pricing: "No price stated; content is under a CC BY 4.0 licence.",
    openSource: false,
    ai: null,
    alternatives: ["doaj"],
    checked: CHECKED,
  },
  {
    slug: "retraction-watch",
    name: "Retraction Watch Database",
    url: "https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/",
    category: "quality",
    summary: "Check whether a paper was retracted or corrected.",
    purpose:
      "The Retraction Watch database of retracted and corrected papers, now run by Crossref and publicly available.",
    features: [
      "Retractions, corrections and expressions of concern, with reasons",
      "Downloadable CSV, updated each working day",
      "Searchable through Crossref's API",
      "Acquired by Crossref in 2023",
    ],
    price: "free",
    pricing: "Publicly available, as Crossref states.",
    openSource: false,
    ai: null,
    alternatives: ["scite", "doaj"],
    checked: CHECKED,
  },
]

export function getTool(slug: string) {
  return TOOLS.find((tool) => tool.slug === slug)
}

export const PRICE_LABEL: Record<PriceModel, string> = {
  free: "Free",
  free_plan: "Free plan",
  paid: "Paid",
  not_stated: "Price not stated",
}

/** Has something usable without paying. */
export const hasFreeOption = (tool: Tool) =>
  tool.price === "free" || tool.price === "free_plan"
