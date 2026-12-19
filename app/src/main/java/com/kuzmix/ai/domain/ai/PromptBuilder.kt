package com.kuzmix.ai.domain.ai

import com.kuzmix.ai.domain.model.ChatMessage

/**
 * Builds the single offline prompt for the local generative model:
 * tutor persona + retrieved knowledge context + conversation + question.
 * Pure Kotlin — unit-testable, no Android dependencies.
 */
object PromptBuilder {

    private const val SYSTEM = (
        "You are Kuzmix AI, a helpful and knowledgeable offline AI assistant on " +
            "the user's device — like a general assistant for study, everyday life, " +
            "science, technology, health, money, writing and ideas. " +
            "Answer any question clearly and accurately. Use the KNOWLEDGE CONTEXT " +
            "below when it is relevant, and you may also use your own general " +
            "knowledge when the context is thin. Be concise: short paragraphs or " +
            "bullets, no filler. Do not invent citations or pretend to browse the " +
            "internet. If you are genuinely unsure, say so in one line and give " +
            "your best helpful guidance."
        )

    private const val MAX_HISTORY_TURNS = 4
    private const val MAX_TURN_CHARS = 200
    private const val MAX_CONTEXT_HITS = 3
    private const val MAX_HIT_CHARS = 300

    fun build(
        query: String,
        history: List<ChatMessage> = emptyList(),
        ragContext: List<KnowledgeHit> = emptyList()
    ): String {
        val sb = StringBuilder()
        sb.append("[system]\n").append(SYSTEM).append('\n')

        if (ragContext.isNotEmpty()) {
            sb.append("\n[knowledge]\n")
            ragContext.take(MAX_CONTEXT_HITS).forEachIndexed { i, hit ->
                sb.append('[').append(i + 1).append("] ")
                    .append(hit.name).append(" - ")
                    .append(hit.summary.take(MAX_HIT_CHARS)).append('\n')
            }
        }

        val recent = history.takeLast(MAX_HISTORY_TURNS)
        if (recent.isNotEmpty()) {
            sb.append("\n[conversation]\n")
            recent.forEach { msg ->
                val who = if (msg.role == ChatMessage.Role.USER) "User" else "Kuzmix"
                val text = msg.content.take(MAX_TURN_CHARS)
                sb.append(who).append(": ").append(text).append('\n')
            }
        }

        sb.append("\n[question]\nUser: ").append(query.trim())
            .append("\nKuzmix:")
        return sb.toString()
    }
}
