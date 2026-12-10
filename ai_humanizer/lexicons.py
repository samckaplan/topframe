"""Word lists and rewrite rules.

These are the only "knowledge" in the tool, and they are plain Python data,
so nothing is loaded from disk and nothing is downloaded at runtime.
"""

# --------------------------------------------------------------------------
# Signals used by the detector
# --------------------------------------------------------------------------

# Phrases that show up again and again in model output. Counted as a density
# (hits per 100 words) rather than a boolean, because one "delve" is noise but
# three in a paragraph is a fingerprint.
CLICHES = (
    "delve into", "delving into", "it is important to note", "it's important to note",
    "in today's fast-paced world", "ever-evolving landscape", "ever-evolving world",
    "in the ever-evolving", "a testament to", "tapestry of", "unlock the potential",
    "navigating the complexities", "navigate the complexities", "leverage the power",
    "seamlessly integrate", "seamlessly integrates", "robust solution", "game-changer",
    "plays a crucial role", "plays a vital role", "a double-edged sword", "the realm of",
    "embark on a journey", "shed light on", "it is worth noting", "it's worth noting",
    "in conclusion", "in summary", "a wide range of", "a myriad of", "various aspects",
    "cutting-edge", "state-of-the-art", "paradigm shift", "holistic approach",
    "comprehensive understanding", "foster collaboration", "unlock value",
    "at the end of the day", "needless to say", "when it comes to", "that being said",
    "first and foremost", "in the realm of", "pivotal role", "underscores the importance",
    "transformative potential", "rich tapestry", "seamless experience",
    "serves as a", "stands as a", "is paramount", "multifaceted", "intricate",
    "elevate your", "curated", "bespoke", "groundbreaking", "pioneering",
    "it is crucial to", "one of the most important aspects", "the key takeaway",
    "unlock the full potential", "a deeper understanding of", "in the grand scheme",
)

# Sentence-initial connectives that models overuse. Detected only in the first
# position of a sentence, where they are the strongest tell.
TRANSITIONS = (
    "furthermore", "moreover", "additionally", "consequently", "therefore",
    "however", "nevertheless", "nonetheless", "ultimately", "notably",
    "importantly", "in conclusion", "in summary", "overall", "similarly",
    "likewise", "thus", "hence", "accordingly", "in addition", "as such",
    "indeed", "specifically", "conversely", "subsequently", "meanwhile",
)

# Openers that make a paragraph feel machine-uniform when repeated.
COMMON_OPENERS = (
    "the", "this", "these", "those", "it", "in", "as", "while", "when", "by",
    "for", "if", "there", "however", "that", "with", "their", "its", "they",
    "a", "an", "to", "at", "on", "from", "such", "many", "most", "some",
)

# --------------------------------------------------------------------------
# Humanizer: cliche -> plainer wording
# --------------------------------------------------------------------------

# Ordered longest-first at import time so "due to the fact that" wins over
# "the fact that".
REPLACEMENTS = (
    ("due to the fact that", "because"),
    ("in today's fast-paced world,", ""),
    ("in today's fast-paced world", ""),
    ("it is important to note that", "note that"),
    ("it's important to note that", "note that"),
    ("it is worth noting that", "keep in mind that"),
    ("it's worth noting that", "keep in mind that"),
    ("in the ever-evolving landscape of", "in"),
    ("in the ever-evolving world of", "in"),
    ("in the realm of", "in"),
    ("navigate the complexities of", "handle"),
    ("navigating the complexities of", "handling"),
    ("unlock the potential of", "get more out of"),
    ("leverage the power of", "use"),
    ("plays a crucial role in", "matters for"),
    ("plays a vital role in", "matters for"),
    ("underscores the importance of", "highlights"),
    ("plays a crucial role", "matters"),
    ("a testament to", "a sign of"),
    ("unlock their full potential", "get the most out of it"),
    ("unlock full potential", "get the most out of it"),
    ("navigate these complexities", "deal with these issues"),
    ("navigating these complexities", "dealing with these issues"),
    ("ever-evolving", "constantly changing"),
    ("a double-edged sword", "a trade-off"),
    ("a wide range of", "many"),
    ("a myriad of", "a lot of"),
    ("in conclusion,", "so,"),
    ("in conclusion", "so"),
    ("in summary,", "in short,"),
    ("in summary", "in short"),
    ("furthermore,", "and"),
    ("furthermore", "and"),
    ("moreover,", "plus,"),
    ("moreover", "plus"),
    ("additionally,", "also,"),
    ("additionally", "also"),
    ("consequently,", "so"),
    ("consequently", "so"),
    ("nevertheless,", "even so,"),
    ("nevertheless", "even so"),
    ("nonetheless,", "even so,"),
    ("nonetheless", "even so"),
    ("therefore,", "so"),
    ("therefore", "so"),
    ("however,", "that said,"),
    ("thus,", "so,"),
    ("hence,", "so,"),
    ("ultimately,", ""),
    ("notably,", ""),
    ("importantly,", ""),
    ("overall,", ""),
    ("similarly,", "likewise,"),
    ("first and foremost,", "first,"),
    ("needless to say,", ""),
    ("that being said,", "still,"),
    ("at the end of the day,", "in the end,"),
    ("when it comes to", "with"),
    ("in order to", "to"),
    ("in a fast-paced, increasingly digital world", "in a world that never logs off"),
    ("in ways few other experiences can match", "in a way almost nothing else does"),
    ("deeply intertwined with", "tied up with"),
    ("finally,", "and"),
    ("beyond preserving heritage", "beyond that"),
    ("most profound forces", "deepest forces"),
    ("one of humanity's oldest rituals", "one of the oldest things we do"),
    ("can instantly transport a person back in time", "can put you right back there"),
    ("strips away social barriers", "drops the usual walls"),
    ("fosters a sense of belonging", "makes people feel they belong"),
    ("is often described as", "is often called"),
    ("passed down survival wisdom", "handed down what they had learned"),
    ("a primary vessel for", "a carrier of"),
    ("most resilient pieces of culture", "most stubborn parts of a culture"),
    ("a number of", "several"),
    ("in the event that", "if"),
    ("prior to", "before"),
    ("subsequent to", "after"),
    ("has the ability to", "can"),
    ("is able to", "can"),
    ("are able to", "can"),
    ("at the present time", "now"),
    ("a significant amount of", "a lot of"),
    ("in spite of the fact that", "although"),
    ("on account of", "because of"),
    ("as a means of", "to"),
    ("with the exception of", "except"),
    ("in the near future", "soon"),
    ("a majority of", "most"),
    ("the majority of", "most"),
    ("in relation to", "about"),
    ("in the process of", "currently"),
    ("take into consideration", "consider"),
    ("make a decision", "decide"),
    ("provide an overview of", "summarize"),
    ("due to", "because of"),
    ("a variety of", "various"),
    ("in an effort to", "to"),
    ("for the most part", "mostly"),
    ("on a regular basis", "regularly"),
    ("in a timely manner", "on time"),
    ("with regard to", "about"),
    ("with respect to", "about"),
    ("in terms of", "for"),
    ("at this point in time", "now"),
    ("the fact that", "that"),
    ("delve into", "dig into"),
    ("delving into", "digging into"),
    ("dive into", "get into"),
    ("embark on", "start"),
    ("shed light on", "explain"),
    ("seamlessly integrates", "fits"),
    ("seamlessly integrate", "fit"),
    ("cutting-edge", "new"),
    ("state-of-the-art", "top-end"),
    ("paradigm shift", "big change"),
    ("transformative potential", "upside"),
    ("transformative", "genuinely useful"),
    ("unprecedented", "huge"),
    ("significant improvements", "real gains"),
    ("significant", "real"),
    ("operational velocity", "speed"),
    ("sustainable growth", "steady growth"),
    ("in an increasingly competitive environment", "in a crowded market"),
    ("an increasingly competitive environment", "a crowded market"),
    ("increasingly competitive environment", "crowded market"),
    ("consistently report", "keep reporting"),
    ("well positioned to", "set up to"),
    ("represents", "is"),
    ("initiatives", "work"),
    ("effectively", "well"),
    ("essential for", "key to"),
    ("driving innovation", "pushing new ideas"),
    ("higher-value", "more useful"),
    ("comprehensive understanding", "full picture"),
    ("content creation", "writing"),
    ("organizations", "companies"),
    ("organisation", "company"),
    ("professionals", "people"),
    ("individuals", "people"),
    ("stakeholders", "the people involved"),
    ("digital transformation", "going digital"),
        ("facilitate", "help"),
    ("facilitates", "helps"),
    ("implement", "set up"),
    ("implements", "sets up"),
    ("optimize", "tune"),
    ("optimise", "tune"),
    ("streamline", "simplify"),
    ("streamlines", "simplifies"),
    ("empower", "let"),
    ("empowers", "lets"),
    ("enable", "let"),
    ("enables", "lets"),
    ("ensure", "make sure"),
    ("ensures", "makes sure"),
    ("prioritize", "focus on"),
    ("prioritise", "focus on"),
    ("methodology", "method"),
    ("ecosystem", "scene"),
    ("landscape", "scene"),
    ("framework", "setup"),
    ("endeavor", "effort"),
    ("commence", "start"),
    ("numerous", "many"),
    ("a host of", "a lot of"),
    ("in essence", "basically"),
    ("subsequently", "later"),
    ("previously", "before"),
    ("comprehensive", "full"),
    ("robust solution", "solid fix"),
    ("robust", "solid"),
    ("holistic approach", "practical approach"),
    ("holistic", "practical"),
    ("underscores the importance", "highlights"),
    ("underscore", "show"),
    ("underscores", "shows"),
    ("pivotal role", "key part"),
    ("pivotal", "key"),
    ("foster collaboration", "get people working together"),
    ("fostering", "building"),
    ("fosters", "builds"),
    ("foster", "build"),
    ("game-changer", "big deal"),
    ("revolutionize", "shake up"),
    ("synergy", "overlap"),
    ("a proliferation of", "a lot of"),
    ("in a nutshell,", "simply,"),
    ("serves as", "is"),
    ("serve as", "are"),
    ("stands as", "is"),
    ("stood as", "was"),
    ("boasts", "has"),
    ("boast", "have"),
    ("showcases", "shows"),
    ("showcase", "show"),
    ("demonstrates", "shows"),
    ("demonstrate", "show"),
    ("constitutes", "is"),
    ("encompasses", "covers"),
    ("necessitates", "needs"),
    ("exhibits", "shows"),
    ("emphasizes", "stresses"),
    ("endeavors", "tries"),
    ("utilizing", "using"),
    ("leveraging", "using"),
    ("utilize", "use"),
    ("utilise", "use"),
    ("leverage", "use"),
    ("tapestry", "mix"),
    ("myriad", "many"),
    ("plethora", "lot"),
)

# --------------------------------------------------------------------------
# Humanizer: formal -> contracted
# --------------------------------------------------------------------------

# Negations first: contracting "is not" -> "isn't" before "it is" -> "it's"
# keeps the results grammatical.
CONTRACTIONS = (
    ("do not", "don't"),
    ("does not", "doesn't"),
    ("did not", "didn't"),
    ("is not", "isn't"),
    ("are not", "aren't"),
    ("was not", "wasn't"),
    ("were not", "weren't"),
    ("cannot", "can't"),
    ("can not", "can't"),
    ("could not", "couldn't"),
    ("should not", "shouldn't"),
    ("would not", "wouldn't"),
    ("will not", "won't"),
    ("have not", "haven't"),
    ("has not", "hasn't"),
    ("had not", "hadn't"),
    ("must not", "mustn't"),
    ("it is", "it's"),
    ("that is", "that's"),
    ("there is", "there's"),
    ("here is", "here's"),
    ("what is", "what's"),
    ("who is", "who's"),
    ("you are", "you're"),
    ("we are", "we're"),
    ("they are", "they're"),
    ("i am", "I'm"),
    ("you will", "you'll"),
    ("we will", "we'll"),
    ("they will", "they'll"),
    ("i will", "I'll"),
    ("you have", "you've"),
    ("we have", "we've"),
    ("they have", "they've"),
    ("i have", "I've"),
    ("let us", "let's"),
    ("it will", "it'll"),
    ("that will", "that'll"),
    ("there will", "there'll"),
    ("you would", "you'd"),
    ("we would", "we'd"),
    ("they would", "they'd"),
    ("i would", "I'd"),
    ("could have", "could've"),
    ("should have", "should've"),
    ("would have", "would've"),
    ("might have", "might've"),
    ("where is", "where's"),
    ("how is", "how's"),
)

# Short discourse markers injected to break up uniform sentence starts.
# Deliberately NOT in TRANSITIONS so they do not count against the rewrite.
# None of these are in COMMON_OPENERS or TRANSITIONS, so adding one cannot
# make the text look *more* machine-written to the detector.
OPENERS = (
    "Honestly, ", "Still, ", "That said, ", "Practically, ",
    "Mostly, ", "Even so, ", "Anyway, ",
)

# A second sentence starting with one of these can be folded into the first
# with ", and", which is how people actually write.
MERGE_STARTS = ("it ", "they ", "this ", "that ", "these ", "those ",
                "we ", "you ", "he ", "she ", "there ")

# After ", and" a sentence only stays a sentence if a real subject follows.
# "and being honest" would become the fragment "And being honest", so those
# splits are skipped.
# After ", and" a split only stays a sentence when a pronoun subject follows.
# Articles are excluded on purpose: "the spices..., and the stews..." is a
# compound subject, and splitting it produces a fragment.
PRONOUN_STARTS = ("it", "they", "we", "you", "he", "she", "i", "this", "that",
                  "these", "those", "there")

# Rough verb detector for split validation. Suffix heuristics in humanize.py
# catch most regular past tense forms; this list catches the irregulars and
# common present-tense verbs.
VERBS = (
    "show", "reflect", "make", "made", "give", "gave", "take", "took", "get",
    "got", "go", "went", "come", "came", "see", "saw", "know", "knew", "think",
    "thought", "say", "said", "tell", "told", "find", "found", "use", "used",
    "need", "want", "help", "keep", "kept", "become", "became", "provide",
    "allow", "create", "build", "work", "live", "move", "carry", "hold",
    "serve", "play", "feel", "felt", "believe", "seem", "appear", "look",
    "try", "start", "begin", "continue", "grow", "change", "turn", "lead",
    "bring", "offer", "mean", "matter", "remain", "include", "share",
    "preserve", "connect", "foster", "encourage", "reduce", "keep", "strips",
    "nourishes", "enriches", "sustains", "evoke", "adapt", "migrate",
)

# A contraction right after one of these would break a complement clause
# ("who we are" must not become "who we're").
COMPLEMENT_HEADS = ("who", "what", "where", "when", "why", "how")

# A dash followed by one of these starts a new clause, so a semicolon is the
# grammatical replacement rather than a comma.
CLAUSE_STARTS = ("it", "they", "we", "you", "he", "she", "i", "this", "that",
                 "these", "those", "there")

# (marker, sentence lead after the split). The lead is what lets a comma
# clause become a real sentence: "the tool, making it fast" ->
# "the tool. That makes it fast." None means "capitalise what follows".
SPLIT_MARKERS = (
    (", and ", "And "),
    (", but ", "But "),
    (", so ", "So "),
    (", yet ", "Yet "),
    (", making ", "That makes "),
    (", allowing ", "That allows "),
    (", ensuring ", "That ensures "),
    (", enabling ", "That enables "),
    (", giving ", "That gives "),
    (", creating ", "That creates "),
    (", resulting in ", "That results in "),
    ("; ", None),
)

# Adverbs that models lean on. Deleting them rarely changes meaning.
INTENSIFIERS = (
    "highly", "extremely", "incredibly", "remarkably", "particularly",
    "notably", "significantly", "substantially", "considerably", "arguably",
    "undoubtedly", "undeniably", "truly", "utterly",
)

# Verbs where "that" is optional in English. Humans drop it constantly;
# models almost never do.
THAT_VERBS = (
    "shows", "show", "suggests", "suggest", "indicates", "indicate",
    "means", "proves", "prove", "believes", "believe", "thinks", "think",
    "said", "say", "found", "finds", "noted", "notes", "confirms", "confirm",
)
