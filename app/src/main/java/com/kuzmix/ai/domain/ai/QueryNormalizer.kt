package com.kuzmix.ai.domain.ai

data class NormalizedQuery(
    val raw: String,
    val normalized: String,
    val tokens: List<String>
)

object QueryNormalizer {

    private val contractions = mapOf(
        "what's" to "what is", "whats" to "what is", "wats" to "what is", "wat" to "what",
        "who's" to "who is", "whos" to "who is",
        "where's" to "where is", "wheres" to "where is",
        "how's" to "how is", "hows" to "how is",
        "why's" to "why is",
        "i'm" to "i am", "i’m" to "i am",
        "you're" to "you are", "you’re" to "you are", "youre" to "you are",
        "we're" to "we are", "they're" to "they are",
        "it's" to "it is", "that's" to "that is", "there's" to "there is",
        "don't" to "do not", "doesn't" to "does not", "didn't" to "did not",
        "isn't" to "is not", "aren't" to "are not", "wasn't" to "was not",
        "can't" to "cannot", "cant" to "cannot", "won't" to "will not",
        "let's" to "let us", "lets" to "let us",
        "could've" to "could have", "should've" to "should have", "would've" to "would have"
    )

    private val slang = mapOf(
        "u" to "you", "ur" to "your", "urs" to "yours",
        "pls" to "please", "plz" to "please", "plse" to "please",
        "thx" to "thanks", "ty" to "thanks",
        "wetin" to "what", "watin" to "what",
        "sabi" to "know", "fit" to "can",
        "abeg" to "please", "una" to "you all",
        "gonna" to "going to", "wanna" to "want to", "gotta" to "got to"
    )

    /**
     * Student shorthand plus British/Nigerian spellings mapped to the
     * American forms used by most corpora (and vice versa). Applied to
     * scoring tokens only — the raw [NormalizedQuery.normalized] text is
     * left untouched so FTS phrase queries keep matching the stored text.
     */
    private val canonicalForms = mapOf(
        // abbreviations students actually type
        "maths" to "mathematics", "math" to "mathematics",
        "bio" to "biology", "chem" to "chemistry", "phys" to "physics",
        "econs" to "economics", "econ" to "economics",
        "govt" to "government", "geog" to "geography",
        "agric" to "agriculture", "fmaths" to "mathematics",
        // British -> American spelling
        "colour" to "color", "colours" to "colors", "coloured" to "colored",
        "behaviour" to "behavior", "behaviours" to "behaviors", "behavioural" to "behavioral",
        "litre" to "liter", "litres" to "liters",
        "metre" to "meter", "metres" to "meters",
        "centimetre" to "centimeter", "centimetres" to "centimeters",
        "kilometre" to "kilometer", "kilometres" to "kilometers",
        "millimetre" to "millimeter", "millimetres" to "millimeters",
        "organise" to "organize", "organised" to "organized", "organising" to "organizing",
        "organisation" to "organization", "organisations" to "organizations",
        "realise" to "realize", "realised" to "realized",
        "recognise" to "recognize", "recognised" to "recognized",
        "summarise" to "summarize", "summarised" to "summarized",
        "memorise" to "memorize", "memorised" to "memorized",
        "apologise" to "apologize", "apologised" to "apologized",
        "specialise" to "specialize", "specialised" to "specialized",
        "emphasise" to "emphasize", "emphasised" to "emphasized",
        "analyse" to "analyze", "analysed" to "analyzed", "analysing" to "analyzing",
        "centre" to "center", "centres" to "centers",
        "defence" to "defense", "offence" to "offense",
        "practise" to "practice", "practised" to "practiced",
        "programme" to "program", "programmes" to "programs",
        "sulphur" to "sulfur", "aluminium" to "aluminum",
        "mould" to "mold", "moulds" to "molds",
        "fibre" to "fiber", "fibres" to "fibers",
        "vapour" to "vapor", "vapours" to "vapors",
        "labour" to "labor", "favour" to "favor", "favourite" to "favorite",
        "neighbour" to "neighbor", "neighbours" to "neighbors",
        "honour" to "honor", "humour" to "humor", "rumour" to "rumor",
        "catalogue" to "catalog", "grey" to "gray", "tyre" to "tire"
    )

    private val stripLeadingCodeContext = Regex("^language\\s*:\\s*[^.]*\\.\\s*", RegexOption.IGNORE_CASE)

    fun normalize(raw: String): NormalizedQuery {
        var text = raw.lowercase().trim()
        text = text.replace(stripLeadingCodeContext, "")
        text = text.replace(Regex("[’‘]"), "'")

        for ((from, to) in contractions) {
            text = text.replace(Regex("(?<=\\s|^)${Regex.escape(from)}(?=\\s|$|[?!.])"), to)
        }
        for ((from, to) in slang) {
            text = text.replace(Regex("(?<=\\s|^)${Regex.escape(from)}(?=\\s|$|[?!.])"), to)
        }

        text = text.replace(Regex("o{3,}"), "o")
        text = text.replace('×', '*').replace('÷', '/').replace('−', '-').replace('–', '-')

        text = text.replace(Regex("[^\\w\\s*+/^().%-]"), " ")
        text = text.replace(Regex("\\s+"), " ").trim()
        text = text.replace(Regex("^[\\s?.,!]+"), "").replace(Regex("[\\s?.,!]+$"), "")

        val tokens = text.split(Regex("\\s+"))
            .filter { it.isNotBlank() }
            .map { it.trim { c -> c in "?.!,;:\"'()" } }
            .filter { it.isNotEmpty() }

        return NormalizedQuery(raw = raw, normalized = text, tokens = tokens)
    }

    val stopwords = setOf(
        "a", "an", "the", "of", "in", "on", "to", "for", "and", "or", "is", "are", "was",
        "were", "be", "been", "being", "it", "its", "this", "that", "these", "those",
        "do", "does", "did", "can", "could", "will", "would", "shall", "should", "may",
        "might", "must", "you", "your", "yours", "i", "me", "my", "we", "our", "they",
        "them", "he", "she", "his", "her", "with", "as", "at", "by", "from", "about",
        "into", "than", "then", "so", "if", "not", "no", "yes", "please", "tell", "give",
        "show", "get", "got", "have", "has", "had", "what", "which", "who", "whom",
        "how", "when", "where", "why", "there", "here", "out", "up", "down", "over",
        "under", "again", "also", "just", "like", "much", "many", "more", "most",
        "some", "any", "all", "anyone", "something", "anything", "one", "two",
        "kuzmix", "assistant", "ai"
    )

    fun contentTokens(tokens: List<String>): List<String> =
        tokens.filter { it.length > 1 && it !in stopwords && !it.all { c -> c.isDigit() } }
            .map { normalizeToken(it) }
            .filter { it.isNotEmpty() }

    /** Spelling/abbreviation canonicalisation for one lowercased word. */
    fun canonicalWord(word: String): String = canonicalForms[word] ?: word

    /**
     * Light, deterministic stemmer for recall: plural/verb endings and a
     * trailing "e" are folded so "organism"/"organisms", "study"/"studies"/
     * "studied" and "produce"/"produced"/"producing" land on the same key.
     * Both the index and the query run through THIS function, so exotic
     * outputs ("species" -> "specy") are harmless — they still match.
     * Non-letter tokens (numbers, formulas) are returned unchanged.
     */
    fun stem(word: String): String {
        if (word.length < 4 || word.any { !it.isLetter() }) return word
        var w = word
        w = when {
            w.endsWith("ied") && w.length > 4 -> w.dropLast(3) + "y"
            w.endsWith("ies") && w.length > 4 -> w.dropLast(3) + "y"
            w.endsWith("sses") -> w.dropLast(2)
            w.endsWith("ches") || w.endsWith("shes") || w.endsWith("xes") || w.endsWith("zes") ->
                w.dropLast(2)
            w.endsWith("ses") && w.length > 4 -> w.dropLast(2)
            w.endsWith("s") && !w.endsWith("ss") && !w.endsWith("us") && !w.endsWith("is") ->
                w.dropLast(1)
            else -> w
        }
        var verbTrimmed = false
        w = when {
            w.endsWith("ing") && w.length > 5 -> { verbTrimmed = true; w.dropLast(3) }
            w.endsWith("ed") && w.length > 4 -> { verbTrimmed = true; w.dropLast(2) }
            else -> w
        }
        // Collapse the doubled consonant that -ing/-ed leaves behind
        // ("running" -> "runn" -> "run", "stopped" -> "stopp" -> "stop").
        // Plural trimming never triggers this, so "cells" stays "cell"
        // and the singular "cell" keeps matching it.
        if (verbTrimmed && w.length > 3) {
            val last = w.last()
            if (w[w.length - 2] == last && last !in "aeiou") w = w.dropLast(1)
        }
        if (w.length > 4 && w.endsWith("e")) w = w.dropLast(1)
        return if (w.length >= 3) w else word
    }

    /** Canonicalised + stemmed form used for every scoring comparison. */
    fun normalizeToken(token: String): String = stem(canonicalWord(token))

    private val leadingInterrogative = Regex(
        "^(what('s| is| are| was| were)?|who('s| is| was| were)?|where('s| is| are| was| were)?|" +
            "when('s| is| are| was| were)?|why('s| is| are| was| were)?|how('s| does| do| did| is| are| was| were)?|" +
            "which('s| is| are| was| were)?|define|explain|describe|tell me about|what do you mean by|" +
            "difference between|compare|list|give me|show me|name)(?:\\s+|$)",
        RegexOption.IGNORE_CASE
    )
    private val leadingAuxiliary = Regex("^(is|are|was|were|do|does|did|can|could|will|would|should)(?:\\s+|$)")

    /**
     * Phrase text for the FTS adjacency tier: leading question words /
     * auxiliaries stripped, whitespace collapsed — but EVERY other word
     * kept, including stopwords. FTS indexes stopwords and they sit
     * between content words in real text ("laws OF motion"), so the old
     * stopword-stripped phrase ("laws motion") never matched anything.
     * The string is already lowercased/punct-normalized by [normalize].
     */
    fun phraseText(nq: NormalizedQuery): String {
        var t = nq.normalized
        t = t.replace(leadingInterrogative, "")
        t = t.replace(leadingAuxiliary, "")
        t = t.replace(Regex("^[\\s?.,!]+|[\\s?.,!]+$"), "").trim()
        return t
    }

    fun stripPunct(text: String): String =
        text.lowercase().replace(Regex("[^\\w\\s]"), " ").replace(Regex("\\s+"), " ").trim()

    /**
     * Bounded Levenshtein distance between [a] and [b] (single-character
     * insert / delete / substitute): the real distance when it is <= [max],
     * otherwise [max] + 1 as an early-out sentinel. The two-row DP abandons
     * a row as soon as every cell exceeds the budget, so it is cheap enough
     * for on-the-fly typo tolerance ("buology" ~ "biology") without ever
     * becoming a general fuzzy matcher.
     */
    fun editDistanceAtMost(a: String, b: String, max: Int): Int {
        if (a == b) return 0
        if (kotlin.math.abs(a.length - b.length) > max) return max + 1
        if (a.isEmpty() || b.isEmpty()) {
            val d = maxOf(a.length, b.length)
            return if (d <= max) d else max + 1
        }
        var prev = IntArray(b.length + 1) { it }
        var cur = IntArray(b.length + 1)
        for (i in 1..a.length) {
            cur[0] = i
            var rowMin = i
            for (j in 1..b.length) {
                val cost = if (a[i - 1] == b[j - 1]) 0 else 1
                cur[j] = minOf(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
                if (cur[j] < rowMin) rowMin = cur[j]
            }
            if (rowMin > max) return max + 1
            val swap = prev
            prev = cur
            cur = swap
        }
        val d = prev[b.length]
        return if (d <= max) d else max + 1
    }

    /** Convenience: [editDistanceAtMost] within the budget. */
    fun withinEditDistance(a: String, b: String, max: Int): Boolean =
        editDistanceAtMost(a, b, max) <= max
}
