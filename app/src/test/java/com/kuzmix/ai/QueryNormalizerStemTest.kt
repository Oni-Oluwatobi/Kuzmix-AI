package com.kuzmix.ai

import com.kuzmix.ai.domain.ai.QueryNormalizer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Guards the knowledge-model recall upgrades: word-form folding,
 * British/American spelling, and student shorthand. Both the index and
 * the query run through the same functions, so equal outputs here mean
 * a query word will match an indexed word.
 */
class QueryNormalizerStemTest {

    private fun key(word: String) = QueryNormalizer.normalizeToken(word)

    @Test
    fun `plural and singular fold to the same key`() {
        assertEquals(key("organism"), key("organisms"))
        assertEquals(key("cell"), key("cells"))
        assertEquals(key("class"), key("classes"))
        assertEquals(key("box"), key("boxes"))
        assertEquals(key("battery"), key("batteries"))
        assertEquals(key("process"), key("processes"))
    }

    @Test
    fun `verb forms fold to the same key`() {
        assertEquals(key("study"), key("studies"))
        assertEquals(key("study"), key("studied"))
        assertEquals(key("study"), key("studying"))
        assertEquals(key("produce"), key("produced"))
        assertEquals(key("produce"), key("producing"))
        assertEquals(key("run"), key("running"))
        assertEquals(key("stop"), key("stopped"))
    }

    @Test
    fun `british and american spellings fold together`() {
        assertEquals(key("color"), key("colour"))
        assertEquals(key("behavior"), key("behaviour"))
        assertEquals(key("center"), key("centre"))
        assertEquals(key("liter"), key("litre"))
        assertEquals(key("meter"), key("metre"))
        assertEquals(key("organize"), key("organise"))
        assertEquals(key("analyze"), key("analyse"))
        assertEquals(key("sulfur"), key("sulphur"))
        assertEquals(key("practice"), key("practise"))
        assertEquals(key("program"), key("programme"))
    }

    @Test
    fun `student shorthand expands to the subject name`() {
        assertEquals(key("mathematics"), key("maths"))
        assertEquals(key("mathematics"), key("math"))
        assertEquals(key("biology"), key("bio"))
        assertEquals(key("chemistry"), key("chem"))
        assertEquals(key("physics"), key("phys"))
        assertEquals(key("economics"), key("econs"))
        assertEquals(key("government"), key("govt"))
    }

    @Test
    fun `numbers and formulars are left alone`() {
        assertEquals("2", QueryNormalizer.normalizeToken("2"))
        assertEquals("f=ma", key("f=ma"))
    }

    @Test
    fun `content tokens drop stopwords and stem the rest`() {
        val tokens = QueryNormalizer.contentTokens(listOf("what", "is", "the", "organism", "process"))
        assertTrue(tokens.none { it == "the" || it == "is" || it == "what" })
        assertTrue(tokens.contains(key("organism")))
        assertTrue(tokens.contains(key("process")))
    }

    @Test
    fun `fuzzy distance still tolerates a single typo`() {
        assertTrue(QueryNormalizer.withinEditDistance("buology", "biology", 1))
        assertTrue(!QueryNormalizer.withinEditDistance("physics", "chemistry", 2))
    }
}
